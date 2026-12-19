import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pymupdf

import insights
import close_reading
import knowledge
import models
import pdf_layout
import reader


class LayoutTests(unittest.TestCase):
    def test_categorical_multiline_table_and_local_reading(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'survey.pdf'
            with pymupdf.open() as doc:
                page=doc.new_page(width=612,height=792)
                for y in (72,85,160):page.draw_line((58,y),(538,y))
                headers=['Model','Year','Backbone','Task','Modality','Learning','Input','Output']
                positions=(64,175,205,270,339,394,442,489)
                lines=[
                    headers,
                    ['Driving with LLMs','2023','LLaMA','Perception','Vector','FT','Vector','Response'],
                    ['','','','Control','Language','','Query','Actions'],
                    ['Talk2BEV','2023','Flan5XXL','Perception','Vision','ICL','Image','Response'],
                    ['','','Vicuna-13b','Planning','Language','','Query',''],
                    ['GAIA-1','2023','-','Planning','Vision','PT','Video','Video'],
                ]
                for y,row in zip((82,95,107,119,131,143),lines):
                    for x,cell in zip(positions,row):
                        if cell:page.insert_text((x,y),cell,fontsize=9)
                page.insert_text((58,177),'Table 1. Summary of recent models, backbone architecture and training.')
                doc.save(path)
            layout=reader.parse(path,layout=True)
            table=next(t for t in layout['visuals'] if t['kind']=='table')
            self.assertEqual(table['rows'][0],headers)
            self.assertEqual(table['rows'][1],
                             ['Driving with LLMs','2023','LLaMA','Perception / Control',
                              'Vector / Language','FT','Vector / Query','Response / Actions'])
            self.assertEqual(table['rows'][2][2],'Flan5XXL / Vicuna-13b')
            rows=pdf_layout.table_passages(table)
            self.assertTrue(any('Backbone: LLaMA' in row and 'Task: Perception / Control' in row for row in rows))
            self.assertFalse(any('跨列 / 未对齐' in row for row in rows))
            paper=dict(title='A Survey on Methods',key='fixture',local=path.name,level='全文',claims=[])
            with patch.object(knowledge,'paper_layout',return_value=layout):
                guide=close_reading.detail(paper,layout['reading'])
            items=[i for section in guide['sections'] for i in section['items']]
            tables=[i for i in items if i.get('table')]
            self.assertEqual(len(tables),1)
            self.assertEqual(tables[0]['table'][0],headers)
            self.assertFalse(any(' | Model:' in i['text'] or '跨列 / 未对齐' in i['text'] for i in items))

    def test_table_figure_equation_and_late_appendix(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'layout.pdf'
            doc=pymupdf.open()
            page=doc.new_page()
            page.insert_text((60,85),'Table 1: Main Results on Dataset A')
            for y in (100,128,156,184):
                page.draw_line((60,y),(400,y))
            for x in (60,180,290,400):
                page.draw_line((x,100),(x,184))
            for y,row in zip((116,144,172),[('Model','Accuracy','F1'),
                                          ('OurModel','92.5','90.1'),('Baseline','85.0','80.0')]):
                for x,cell in zip((65,185,295),row):
                    page.insert_text((x,y),cell)
            page.draw_rect((60,230,330,320))
            page.insert_text((95,270),'Encoder and decoder')
            page.insert_text((60,340),'Figure 1: Architecture of the model')
            page.insert_text((120,390),'x = y + z (1)')
            for _ in range(150):doc.new_page()
            doc[-1].insert_text((60,80),'Appendix')
            doc[-1].insert_text((60,105),'We use a learning rate of 0.0003 for the supplementary ablation experiments.')
            doc.save(path)
            doc.close()
            data=reader.parse(path,layout=True)
            self.assertEqual(data['pages'],151)
            self.assertTrue(any(page==151 and '0.0003' in s for page,_,s in data['reading']))
            table=next(item for item in data['visuals'] if item['kind']=='table')
            self.assertEqual(table['rows'][1],['OurModel','92.5','90.1'])
            figure=next(item for item in data['visuals'] if item['kind']=='figure')
            self.assertEqual(figure['page'],1)
            self.assertTrue(any(item['kind']=='equation' for item in data['visuals']))
            self.assertTrue(base64.b64decode(pdf_layout.render_region(path,1,figure['bbox'])).startswith(b'\x89PNG'))
            paper=dict(key='fixture',level='全文',local=path.name,claims=[])
            with patch.object(knowledge,'CACHE',path.parent):
                chunks=knowledge.chunks(paper)
            rows=[text for page,section,text in chunks if section.startswith('表格原文')]
            self.assertTrue(any('OurModel' in row and 'Accuracy: 92.5' in row for row in rows))
            matrix=insights.profile(paper,1,chunks)
            self.assertIn('Accuracy',matrix['指标']['labels'])
            self.assertEqual(matrix['结果']['page'],1)

    def test_confident_columns_read_left_before_right(self):
        blocks=[dict(bbox=(320,55,500,90),label='right-first'),
                dict(bbox=(45,55,220,90),label='left-first'),
                dict(bbox=(320,100,500,130),label='right-second'),
                dict(bbox=(45,100,220,130),label='left-second')]
        self.assertEqual([b['label'] for b in pdf_layout.reading_order(blocks,595)],
                         ['left-first','left-second','right-first','right-second'])

    @unittest.skipUnless(pdf_layout.ocr_helper(),'macOS OCR helper has not been built')
    def test_macos_ocr_recovers_image_only_page(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'scan.pdf'
            with pymupdf.open() as source, pymupdf.open() as scan:
                page=source.new_page()
                page.insert_text((55,100),'We introduce a reliable scanning experiment.',fontsize=22)
                pix=page.get_pixmap(dpi=170)
                page=scan.new_page()
                page.insert_image(page.rect,pixmap=pix)
                scan.save(path)
            layout=reader.parse(path,layout=True)
            self.assertEqual(layout['ocrPages'],[1])
            self.assertTrue(any('scanning experiment' in text.lower() for _,_,text in layout['segments']))
            self.assertEqual(reader.parse(path)['pages'],1)

    def test_optional_vision_model_receives_image_with_caption(self):
        item=dict(id='2-0',page=2,kind='figure',caption='Figure 1: architecture')
        response={'choices':[{'message':{'content':'图中包括编码器。'}}]}
        with patch.object(models,'vision_config',return_value=models.Config('vision','https://example.org','test-key')), \
             patch.object(models,'request',return_value=response) as request:
            result=models.analyze_visual(b'png',item,'Test paper')
        payload=request.call_args.args[2]
        self.assertIn('Figure 1',payload['messages'][1]['content'][0]['text'])
        self.assertTrue(payload['messages'][1]['content'][1]['image_url']['url'].startswith('data:image/png;base64,'))
        self.assertEqual(result['page'],2)
