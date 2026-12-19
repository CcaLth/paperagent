"""Query expansion and short, scope-local context for paper questions."""
import re
from typing import NamedTuple

BASELINE_TERM=re.compile(
    r'(?:(?:本文|论文)(?:中|的)?\s*)?(?:baselines?|(?:实验|对比)?基线(?:模型|方法)?|对比方法)'
    r'\s*(?:是什么|有哪些|是哪几种|是哪些)?[？?。]?',re.I)
BASELINE_QUERY='What are the baseline approaches for comparison in this paper? List the baselines, explaining each approach.'

class Topic(NamedTuple):
    focus:str
    query:str
    alternate:str

BASELINE=Topic('论文实际比较了哪些基线方法？分别说明做法，排除未参评的工作和作者提出的方法。',
               BASELINE_QUERY,'Experimental setup comparison methods baseline results table')
TOPICS={}
def register(names,focus,query,alternate):
    topic=Topic(focus,query,alternate)
    for name in names.split('|'):TOPICS[name]=topic

register('创新|创新点|创新之处|主要创新点|贡献|主要贡献|亮点|novelty|contributions',
         '本文有哪些主要创新？逐点解释与已有方法的差异。每个创新点单独列一条。',
         'What are the main contributions and novel ideas proposed in this paper?',
         'Abstract introduction we propose introduce contributions previous approaches')
register('原理|基本原理|基础原理|核心原理|工作原理|原理介绍|研究方法|方法|核心方法|怎么工作|principle|method',
         '用通俗中文说明本文方法的基本原理、关键模块以及它们如何协作。',
         'How does the proposed framework work? Overview of the architecture, core modules and components.',
         'What are the steps of the proposed method? The framework consists of components.')
register('怎么实现|如何实现|怎么做|实现|实现过程|实现细节|技术路线|流程|步骤|implementation',
         '按执行顺序介绍本文的实现步骤、各步输入和输出。',
         'How is the proposed framework implemented step by step? Describe the modules and their implementation details.',
         'Implementation details procedure algorithm pipeline steps training inference')
register('缺点|不足|不足之处|局限|局限性|缺陷|问题与不足|limitations|weaknesses',
         '论文报告了哪些局限、失败情形和改进方向？',
         'What limitations and failure cases do the authors report?',
         'Discussion limitations challenges drawbacks error analysis future work')
register('结果|实验|实验结果|效果|实验效果|性能|results',
         '本文的主要实验结果如何？说明指标、数据集及对照组。',
         'What are the main results in the performance comparison table?',
         'Evaluation results table performance accuracy experiments comparison')
register('数据集|数据|datasets|dataset','本文使用了哪些数据集？说明来源、规模和用途。',
         'Which datasets are used for training and evaluation?', 'Data collection benchmark dataset split examples statistics')
register('消融|消融实验|ablation','消融实验移除了哪些组件？各项指标如何变化？',
         'What ablation experiments assess the individual components?', 'Ablation study variants effect without module results')
register('总结|概括|讲了什么|主要内容|摘要|summary','概括本文研究的问题、方法和主要结论。',
         'What problem does the paper address and how does it solve it?', 'Abstract overview introduction conclusion')
register('研究背景|背景|动机|研究动机|motivation','介绍研究背景和动机，指出已有方法的不足。',
         'What motivates this research?', 'Introduction motivation related work existing limitations gap')
register('指标|评价指标|评估指标|metrics','论文如何评价方法效果？说明评价指标及含义。',
         'Which evaluation metrics are used?', 'Evaluation protocol metrics accuracy score definition')

def topic_for(question):
    if BASELINE_TERM.fullmatch(question):return BASELINE
    q=question.strip(' \t\n。？?！!').lower()
    q=re.sub(r'^(?:请问|请|介绍一下|解释一下)?(?:这篇论文|本文|论文|这篇文章)?(?:中|的)?(?:有哪些|有什么)?','',q).strip()
    q=re.sub(r'(?:是什么|有哪些|是啥|有什么|是什么呢|呢)$','',q).strip()
    if BASELINE_TERM.fullmatch(q):return BASELINE
    return TOPICS.get(q)

ORDINAL=re.compile(r'第\s*([一二三四五六七八九十]|\d{1,2})\s*(?:个|点|项|条|种|步|部分|篇|段|章)')
FOLLOW=re.compile(r'它|该方法|这个|这种|这项|这些|上[一文]|刚才|上述|前面|其中|前者|后者|他们|继续|详细|具体说|再讲|展开|再解释|举个例|有什么区别|^为什么[呢？?。]*$|^(?:那|还有|然后)|呢[？?。]?$|\b(?:they|it|its|this method|tell me more)\b',re.I)
LEGACY_SUFFIX='\n'+BASELINE_QUERY

def short_question(text):
    if text.endswith(LEGACY_SUFFIX) and BASELINE_TERM.fullmatch(text[:-len(LEGACY_SUFFIX)]):
        return text[:-len(LEGACY_SUFFIX)]
    return text

def plan(question,prior):
    """Only carry turns across explicit follow-ups. Old evidence IDs never enter the prompt."""
    topic=topic_for(question)
    ordinal=ORDINAL.search(question)
    follow=bool(prior and (ordinal or FOLLOW.search(question)) and not topic)
    turns=[]
    anchors=[]
    focus=topic.focus if topic else question
    search=topic.query if topic else question
    alternate=topic.alternate if topic else question+' definition explanation method experiments results discussion'
    if follow:
        # Stop at the most recent change of topic. A short standalone query starts a new thread.
        for msg in reversed(prior[-2:]):
            answers=[a['text'][:160] for a in msg['answer'][:8]]
            turns.insert(0,dict(question=short_question(msg['question'])[:200],answers=answers))
            if not msg.get('followup'):break
        last=prior[-1]
        answers=last['answer']
        target=None
        if ordinal and not ordinal[0].endswith(('篇','章','步','段','部分')):
            value=ordinal[1]
            pos=int(value) if value.isdigit() else '一二三四五六七八九十'.index(value)+1
            if 1<=pos<=len(answers):target=answers[pos-1]
        if target:
            context=target['text'][:200]
            wanted=target['refs']
            focus='结合上一轮第 '+str(pos)+' 条回答「'+context[:80]+'」解释：'+question
        else:
            context=' '.join(turns[-1]['answers'])[:200] or turns[-1]['question']
            wanted=[rid for item in answers for rid in item['refs']]
            focus='结合上一轮「'+turns[-1]['question'][:70]+'」回答：'+question
        refs={r['id']:r for r in last['refs']}
        anchors=[refs[rid] for rid in dict.fromkeys(wanted) if rid in refs][:2]
        if not answers and not last.get('supplement'):
            anchors=last['refs'][:1]
        search=question+' '+context
        subtopic=next((t for name,t in TOPICS.items() if len(name)>=2 and name in question),None)
        if re.search('区别|对比|不同',question):hint='comparison differences existing methods versus previous work'
        elif subtopic:hint=subtopic.alternate
        else:hint=anchors[0]['content'][:160] if anchors else context
        alternate=turns[0]['question']+' '+question+' '+hint
    return dict(focus=focus,query=search,alternate=alternate,turns=turns,anchors=anchors,
                expanded=bool(topic),baseline=topic==BASELINE)
