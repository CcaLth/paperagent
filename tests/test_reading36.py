import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import close_reading, insights, knowledge, models, reader
from paper_types import TEMPLATES, classify


class ReadingQualityTests(unittest.TestCase):
    def test_academic_sentence_boundaries_and_transitions(self):
        a='Some researchers extend their models to other languages (e.g. Chinese) with limited training data.'
        b='Smith et al. report comparable results when using the same data.'
        c='The authors report an accuracy of 94.5 percent after adaptation.'
        d='In this section, we introduce each module in sequence.'
        self.assertEqual(list(reader.sentences(' '.join([a,b,c,d]))),[a,b,c])
        self.assertFalse(reader.usable_sentence('Chinese) with relatively limited training corpus [33], [34].'))
        self.assertIn('Fig. 2',next(reader.sentences('The authors visualize their findings in Fig. 2 and explain the differences.')))

    def test_type_and_scope(self):
        for title,expected in [
            ('A Survey on Language Models','survey'),('We Benchmark: An Evaluation Benchmark','benchmark'),
            ('DialogBase: A Dataset for Dialogue','dataset'),('A Theory of Neural Computation','theory'),
            ('Learning from Context','method'),
        ]:
            with self.subTest(title=title):
                self.assertEqual(classify(dict(title=title),[]),expected)
                self.assertGreaterEqual(len(TEMPLATES[expected]),5)
        blocks=[
            (1,'Introduction','We present a novel method to classify images under resource constraints.'),
            (2,'Related Work','Woodpecker [12] surpasses 95% accuracy in the benchmark experiments.'),
            (4,'Experiments','Our model achieves 85% accuracy under the default experiment settings.'),
        ]
        guide=close_reading.detail(dict(title='A method for classifying photos'),blocks)
        self.assertIn('85%',json.dumps(guide,ensure_ascii=False))
        self.assertNotIn('Woodpecker',json.dumps(guide,ensure_ascii=False))

    def test_survey_gets_late_challenges_and_related_work_label(self):
        blocks=[
            (1,'Abstract','We summarize and review recent progress in multimodal large language models.'),
            (1,'Introduction','In this section, we introduce each module in sequence.'),
            (6,'Evaluation','AMBER is an LLM-free benchmark for automated evaluation of multimodal hallucination.'),
            (13,'Challenges and Future Directions','Current models are limited in processing multimodal information of long context.'),
        ]
        guide=close_reading.detail(dict(title='A Survey on Multimodal Language Models'),blocks)
        sections={s['title']:s['items'] for s in guide['sections']}
        self.assertEqual(len(sections),9)
        self.assertIn('计算机视觉专项',sections)
        self.assertIn('long context',sections['当前挑战'][0]['text'])
        self.assertEqual(sections['数据与评测'][0]['attribution'],'综述涉及的研究')
        self.assertNotIn('each module',json.dumps(guide,ensure_ascii=False))

    def test_revision_rechecks_and_preserves_human_cache(self):
        p=dict(title='A Survey on Examples',level='摘要',sha256='e'*64,
               abstract='Traditional methods face a significant challenge when observations are incomplete.')
        with tempfile.TemporaryDirectory() as tmp,patch.object(close_reading,'DATA',Path(tmp)):
            path=Path(tmp)/'reading'
            path.mkdir()
            human=path/(p['sha256']+'.json')
            original=dict(kind='人工详读',sha256=p['sha256'],sections=[dict(title='研究背景',items=[])])
            human.write_text(json.dumps(original))
            responses=[
                dict(sections=[dict(title='研究背景',items=[dict(label='问题',text='初稿',refs=['E1'])])]),
                {'checks':[{'index':0,'pass':False,'query':'observations incomplete'}]},
                dict(sections=[dict(title='研究背景',items=[dict(label='问题',text='修订稿',refs=['E1'])])]),
                {'checks':[{'index':0,'pass':True}]},
            ]
            with patch.object(models,'structured',side_effect=responses) as call:
                guide,cached=close_reading.model_reading(p,models.current(),refresh=True)
                self.assertFalse(cached)
                self.assertEqual(guide['sections'][0]['items'][0]['text'],'修订稿')
                self.assertEqual(call.call_count,4)
                self.assertEqual(close_reading.model_reading(p,models.current()),(guide,True))
                self.assertEqual(json.loads(human.read_text()),original)
