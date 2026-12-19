"""LangChain adapter for the existing local model settings and usage accounting."""
import json
from typing import Any
from pydantic import Field
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.utils.function_calling import convert_to_openai_tool
from langchain_core.utils.json import parse_json_markdown
import models

class BudgetExceeded(ValueError):pass

class PaperModel(BaseChatModel):
    provider: Any = Field(exclude=True,repr=False)
    meter: Any = Field(exclude=True,repr=False)
    max_calls: int = 14
    max_total_tokens: int = 60000
    output_limit: int = 2400

    @property
    def _llm_type(self):return 'paper-agent-local-provider'

    @property
    def _identifying_params(self):return {'model':self.provider.model}

    def bind_tools(self,tools,*,tool_choice=None,**kwargs):
        if isinstance(tool_choice,str) and tool_choice not in ('auto','none','required'):
            tool_choice={'type':'function','function':{'name':tool_choice}} if tool_choice!='any' else 'required'
        return self.bind(tools=[convert_to_openai_tool(t) for t in tools],
                         **({'tool_choice':tool_choice} if tool_choice else {}),**kwargs)

    def _generate(self,messages,stop=None,run_manager=None,**kwargs):
        body_messages=[]
        for m in messages:
            role={'system':'system','human':'user','ai':'assistant','tool':'tool'}.get(m.type)
            if not role:raise ValueError('不支持的消息类型')
            row={'role':role,'content':m.content}
            if m.type=='tool':row['tool_call_id']=m.tool_call_id
            if m.type=='ai' and m.additional_kwargs.get('tool_calls'):
                row['tool_calls']=m.additional_kwargs['tool_calls']
            body_messages.append(row)
        estimated=max(1,len(json.dumps(body_messages,ensure_ascii=False))//3)
        output=min(int(kwargs.pop('max_tokens',self.output_limit)),self.output_limit)
        if (self.meter.get('calls',0)>=self.max_calls or
            self.meter.get('estimated',0)+estimated+output>self.max_total_tokens):
            raise BudgetExceeded('本任务已达到模型调用或 Token 预算')
        self.meter['estimated']=self.meter.get('estimated',0)+estimated+output
        body=dict(model=self.provider.model,messages=body_messages,max_tokens=output,
                  **{k:v for k,v in kwargs.items() if k in ('tools','tool_choice','response_format','temperature','parallel_tool_calls')})
        if stop:body['stop']=stop
        if self.provider.base==models.DEEPSEEK:body['thinking']={'type':'disabled'}
        before=self.meter.get('calls',0)
        try:raw=models.request(self.provider,'/chat/completions',body)
        finally:
            if self.meter.get('calls',0)==before:self.meter['calls']=before+1
        try:message=raw['choices'][0]['message']
        except (KeyError,IndexError,TypeError):raise ValueError('模型响应缺少消息') from None
        extra={}
        if isinstance(message.get('tool_calls'),list):extra['tool_calls']=message['tool_calls']
        return ChatResult(generations=[ChatGeneration(message=AIMessage(
            content=message.get('content') or '',additional_kwargs=extra))])

    def typed(self,schema,instruction,payload,max_tokens=2400):
        messages=[SystemMessage(content=instruction),HumanMessage(content=json.dumps(payload,ensure_ascii=False))]
        # Native function calling, with JSON-mode compatibility when a provider returns text.
        try:
            answer=self.with_structured_output(schema,include_raw=True).invoke(messages,max_tokens=max_tokens)
            if answer.get('parsed') is not None:return answer['parsed']
            content=answer.get('raw').content if answer.get('raw') else ''
            if content:return schema.model_validate(parse_json_markdown(content))
        except BudgetExceeded:raise
        except ValueError as exc:
            if any(word in str(exc) for word in ('限流','密钥','余额','权限','未响应','HTTP 5')):raise
        except (TypeError,KeyError,AttributeError):
            pass
        prompt=instruction+' 返回严格 JSON 对象，结构如下：'+json.dumps(schema.model_json_schema(),ensure_ascii=False)
        result=self.bind(response_format={'type':'json_object'},max_tokens=max_tokens).invoke(
            [SystemMessage(content=prompt),messages[1]])
        return schema.model_validate(parse_json_markdown(result.content))

def client(config,meter,**limits):
    return PaperModel(provider=config,meter=meter,**limits)
