"""Reading templates and conservative classification from paper metadata."""
import re
from typing import NamedTuple


class Lens(NamedTuple):
    label: str
    headings: str
    keywords: str
    owner: bool = False
    limit: int = 1


INTRO = 'abstract|introduction|background|摘要|引言|背景'
METHOD = 'methods?|architecture|approach|framework|model|preliminaries|training|方法|架构'
EVAL = 'evaluat|experiment|results?|benchmark|analysis|instruction design|ablation|实验|评测|结果'
DATA = 'dataset|collection|training strategy|corpus|data|数据|语料'
END = 'discussion|conclusion|limitations?|challenges?|future|讨论|结论|局限|挑战|展望'
BACKGROUND = (
    Lens('研究问题', INTRO, r'complementar|motivat|challenges?|objective|(?:inherent|current|existing|traditional).{0,80}(?:lack|limited|blind|cannot)|研究问题|研究动机|难以|旨在', limit=2),
    Lens('已有工作的难点', INTRO, r'limitation|cannot|struggle|bottleneck|lack of|remains?|尚未|不足|瓶颈'),
)
LIMITS = (
    Lens('局限与适用范围', END, r'limitations?|limited|restrictions?|scope|assumptions?|局限|不足|仍然|适用', limit=2),
    Lens('作者提出的后续方向', END, r'future (?:work|research|directions?)|promising|we (?:plan|leave|envision)|could explore|未来|展望|有待', limit=2),
)
TEMPLATES = {
    'method': (
        ('研究背景', BACKGROUND),
        ('核心创新', (Lens('核心贡献', INTRO+'|contribution|conclusion',
                         r'propose|introduce|present|develop|novel|首次|提出|创新', True, 2),)),
        ('方法拆解', (
            Lens('架构与模块', METHOD, r'compris|components?|encoder|decoder|consists? of|模块|架构', True, 2),
            Lens('执行流程与输入输出', METHOD, r'at each|first|then|pipeline|algorithm|input|output|执行|流程|输入|输出', True, 2),
            Lens('训练与优化', METHOD+'|training', r'optim|pre-?train|fine-?tun|loss function|batch size|学习率|训练|损失', True, 2),
        )),
        ('实验与结果', (
            Lens('数据与任务', EVAL+'|'+DATA, r'dataset|benchmark|tasks?|sentences?|wmt|glue|数据集|任务', True, 2),
            Lens('对照与指标', EVAL, r'baselines?|compar|metric|accuracy|BLEU|F1|指标|基线', True, 2),
            Lens('关键结果', EVAL+'|abstract', r'achiev|outperform|improv|results? (?:show|demonstrate)|准确率|提升|结果表明', True, 2),
            Lens('消融与效率', EVAL, r'ablat|runtime|efficien|sensitivity|gpu|消融|耗时|效率', True),
        )),
        ('局限与展望', LIMITS),
    ),
    'survey': (
        ('研究背景', BACKGROUND),
        ('综述贡献', (
            Lens('综述范围与组织框架', INTRO+'|conclusion|scope', r'(?:we|this survey|this paper|our survey).{0,95}(?:review|summariz|survey|trace|provid|depic|categor|formulation)|综述|梳理', limit=2),
            Lens('覆盖主题与区别', INTRO+'|conclusion', r'we (?:present|extend|introduce|continue|review|discuss|cover)|existing surveys?|能力扩展|覆盖范围|本文梳理', limit=3),
        )),
        ('技术体系', (
            Lens('通用架构与训练策略', METHOD+'|training|interface|encoder|pre-trained', r'architecture|encoder|modalit|interface|instruction.tuning|alignment|架构|训练|对齐', limit=3),
            Lens('扩展能力与技术', r'extensions?|techniques|hallucination|reasoning|learning|扩展|技术', r'granular|multilingual|modalit|hallucinat|chain.of.thought|in.context|视觉推理|幻觉|思维链', limit=2),
        )),
        ('发展脉络', (Lens('代表性工作与演进', INTRO+'|history|development|extensions?|timeline|evolution',
                        r'early|initial|preliminary|subsequent|recent works?|timeline|evolv|histor|早期|演进|发展历程', limit=3),)),
        ('方法对比', (Lens('技术路线与适用条件', METHOD+'|mitigation|paradigms|reasoning|extensions?|comparison',
                        r'divided|compar|categor|different|trade.off|in contrast|discriminative|generative|training.free|finetuning|对比|分为|权衡', limit=3),)),
        ('数据与评测', (Lens('文献中采用的数据集和评估方式', EVAL+'|'+DATA,
                         r'datasets?|benchmarks?|metrics?|closed.set|open.set|automat|manual evaluation|数据集|评测|指标', limit=3),)),
        ('当前挑战', (Lens('综述总结的技术瓶颈', END,
                          r'limited|lack|difficult|rudimentary|challeng|room for improvement|fail|不足|瓶颈|挑战', limit=4),)),
        ('未来方向', (Lens('作者讨论的研究方向', END,
                          r'future|promising|potentia[ll]|should|improve|exploration|need for|有待|未来|改进', limit=3),)),
    ),
    'dataset': (
        ('研究背景', BACKGROUND),
        ('数据集贡献', (Lens('数据范围与规模', INTRO+'|'+DATA,r'dataset|corpus|samples?|instances?|数据集|语料|规模',True,2),)),
        ('数据构建', (
            Lens('收集来源与抽样', DATA,r'collect|sampl|source|filter|采集|抽样|来源',True,2),
            Lens('标注与质量控制', DATA+r'|annotation|quality',r'annotat|quality|agreement|validat|标注|质量|一致性',True,2),
        )),
        ('划分与基线', (Lens('训练测试划分与基线', DATA+'|'+EVAL,r'split|baselines?|evaluation|training|划分|基线',True,2),)),
        ('局限与展望', LIMITS),
    ),
    'benchmark': (
        ('研究背景', BACKGROUND),
        ('评测贡献', (Lens('评测范围与设计', INTRO+'|'+EVAL,r'benchmark|evaluate|framework|评测|基准',True,2),)),
        ('任务与指标', (
            Lens('任务及数据来源', EVAL+'|'+DATA,r'tasks?|dataset|instruction|sample|任务|数据|样本',True,2),
            Lens('指标与评测协议', EVAL,r'metric|accuracy|score|protocol|fair|指标|协议|得分',True,2),
        )),
        ('基线与性能', (Lens('评测对象及结果', EVAL+r'|perception|cognition',
                         r'baselines?|compar|accuracy|achiev|results?|模型|准确率|基线',True,3),)),
        ('局限与展望', LIMITS),
    ),
    'theory': (
        ('研究背景', BACKGROUND),
        ('理论贡献', (Lens('主要命题与结论', INTRO+'|theorem|main results|理论',r'theorem|bound|prove|guarantee|定理|结论|界',True,2),)),
        ('假设与定义', (Lens('符号、假设和适用条件', r'preliminaries|definition|assumptions?|setting|定义|假设',r'assum|defin|let |given|condition|假设|定义|条件',limit=3),)),
        ('定理与证明', (
            Lens('定理与边界', r'theorem|main results|proof|理论|定理',r'theorem|lemma|asymptot|upper bound|lower bound|定理|引理|上界|下界',limit=3),
            Lens('证明要点', r'proof|analysis|证明',r'proof|therefore|induction|inequality|证明|不等式|归纳',limit=2),
        )),
        ('局限与展望', LIMITS),
    ),
}

NAMES = {'method':'方法型','survey':'综述型','dataset':'数据集型','benchmark':'评测型','theory':'理论型'}


def classify(paper, blocks):
    """Prefer intentional title signals, then the authors' own abstract and section structure."""
    title = paper.get('title','').casefold()
    if re.search(r'\b(?:a|an|the|systematic|comprehensive|literature|scoping) (?:\w+ ){0,2}(?:survey|review)\b|'
                 r':\s*(?:a\s+)?(?:survey|review)\b|^(?:survey|review) (?:on|of)\b|综述|系统性回顾',title):
        return 'survey'
    if re.search(r'\bbenchmark(?:ing)?\b|评测基准|基准测试',title):
        return 'benchmark'
    if re.search(r'\b(?:dataset|corpus)\b|数据集|语料库',title):
        return 'dataset'
    if re.search(r'\b(?:theory|theorem|theoretical|convergence|lower bounds?|upper bounds?)\b|定理|理论分析|收敛性',title):
        return 'theory'
    context = ' '.join((paper.get('abstract') or '',
                        *(s for page, section, s in blocks if 'abstract' in section.casefold() or section=='摘要')))[:7500]
    for kind, pattern in (
        ('survey',r'\bthis survey\b|\bwe (?:survey|systematically review)\b|本文综述|本综述'),
        ('benchmark',r'\bwe (?:introduce|present|propose|develop) [^.]{0,90}\b(?:benchmark|evaluation suite)\b|本文提出.{0,25}评测基准'),
        ('dataset',r'\bwe (?:introduce|present|release|construct) [^.]{0,90}\b(?:dataset|corpus)\b|本文发布.{0,25}数据集'),
        ('theory',r'\bwe prove\b.{0,110}\b(?:theorem|lower bound|upper bound|convergence)\b|我们证明.{0,40}(?:定理|收敛)'),
    ):
        if re.search(pattern,context,re.I):
            return kind
    headings = {section.casefold() for _,section,_ in blocks}
    if sum(bool(re.search(r'theorem|proof|lemma|定理|证明',h)) for h in headings)>=2:
        return 'theory'
    return 'method'

# The genre lenses and the subject-specific lenses are complementary.
DOMAIN_LENSES={
    'embedded':('嵌入式软硬件研读',(
        Lens('硬件平台与外设',r'hardware|platform|implementation|architecture|硬件|平台|外设',
             r'STM32\w*|ESP32\w*|microcontroller|Cortex|sensor|GPIO|ADC|UART|I2C|SPI|硬件|传感器|接口',limit=3),
        Lens('固件与实时执行',r'firmware|software|implementation|scheduling|方法|实现',
             r'RTOS|interrupt|firmware|scheduler|DMA|timer|embedded software|中断|固件|定时器|实时',limit=3),
        Lens('资源消耗和性能',r'experiment|evaluation|performance|results|实验|结果',
             r'latency|memory|RAM|flash|power|throughput|sampling rate|实时性|内存|功耗|延迟',limit=3))),
    'control':('自动控制专属研读',(
        Lens('系统模型与假设',r'model|system|preliminaries|problem|模型|系统',
             r'state[- ]space|plant|dynamics|transfer function|disturbances?|系统模型|状态空间|扰动',limit=3),
        Lens('控制律与稳定性',r'method|controller|control|theorem|proof|控制|证明',
             r'Lyapunov|stability|feedback|control law|PID|predictive control|convergence|控制律|稳定性|李雅普诺夫',limit=3),
        Lens('仿真和实物验证',r'experiment|simulation|evaluation|results|实验|仿真',
             r'tracking error|settling time|overshoot|simulation|hardware|误差|超调|仿真|实验',limit=3))),
    'electronics':('电子工程专属研读',(
        Lens('电路拓扑与器件参数',r'circuit|topology|design|implementation|电路|拓扑',
             r'topology|MOSFET|IGBT|inductor|capacitor|switching|amplifier|拓扑|器件|电感|电容',limit=3),
        Lens('工作机理与参数设计',r'principle|method|operation|analysis|原理|设计',
             r'duty cycle|switching frequency|voltage|current|waveform|占空比|电压|电流|频率',limit=3),
        Lens('测量结果与效率',r'experiment|evaluation|results|measurement|实验|测量',
             r'efficiency|ripple|power loss|temperature|noise|measurement|效率|纹波|损耗|测量',limit=3))),
    'rag':('检索增强生成专项',(
        Lens('索引、检索与证据粒度',METHOD+'|retrieval|index',r'index|retriev|chunk|rerank|embedding|索引|检索|重排',limit=3),
        Lens('生成、反思与事实性',METHOD+'|'+EVAL,r'generator|reflection|critique|faithful|factual|grounded|生成|反思|事实性',limit=3))),
    'vision':('计算机视觉专项',(
        Lens('视觉架构与训练目标',METHOD,r'encoder|backbone|feature|resolution|loss|attention|视觉|特征|损失',limit=3),
        Lens('数据集与性能口径',EVAL+'|'+DATA,r'mAP|IoU|accuracy|dataset|benchmark|resolution|数据集|指标',limit=3))),
    'llm':('语言模型与智能体专项',(
        Lens('训练策略与推理机制',METHOD,r'pretrain|fine-tun|instruction|reasoning|inference|alignment|训练|推理|对齐',limit=3),
        Lens('工具、规划与消融',METHOD+'|'+EVAL,r'tool|planning|memory|ablation|benchmark|agent|工具|规划|消融',limit=3))),
}
def template_for(paper_type,paper):
    import domains
    domain=domains.paper_domain(paper)
    base=TEMPLATES[paper_type]
    return base+(DOMAIN_LENSES[domain],) if domain in DOMAIN_LENSES else base
