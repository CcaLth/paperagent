import io, json, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
import pymupdf, docx, pptx
from xml.etree import ElementTree as ET
import agent, models, research, server, publishing, sources, zotero_local

class Workflow(unittest.TestCase):
    def test_office_files(self):
        r=server.record('rag')
        with zipfile.ZipFile(io.BytesIO(publishing.export(r,'office.zip'))) as z:
            with zipfile.ZipFile(io.BytesIO(z.read('comparison.xlsx'))) as x:
                rows=ET.fromstring(x.read('xl/worksheets/sheet2.xml')).findall('.//{*}row')
                self.assertEqual(len(rows),2+sum(len(p['claims']) for p in r['papers']))
            slides=pptx.Presentation(io.BytesIO(z.read('briefing.pptx'))).slides
            self.assertIn('P1-',slides[1].notes_slide.notes_text_frame.text)
            self.assertEqual(docx.Document(io.BytesIO(z.read('review.docx'))).paragraphs[0].text,r['query'])
            with pymupdf.open(stream=z.read('review.pdf'),filetype='pdf') as pdf:
                self.assertIn(r['query'],pdf[0].get_text())
    def test_planning(self):
        found=[p for p in sources.library() if p['arxiv'] in ('2005.11401','2310.11511','2401.15884')]
        logs=[]
        with patch.object(sources,'search',return_value=found) as search:
            result=research.investigate('retrieval', '综合检索',3,0,lambda *x:logs.append(x),lambda:None,agent.study)
        self.assertEqual(len(result),3)
        self.assertGreaterEqual(search.call_count,2)
        self.assertLessEqual(search.call_count,3)
        self.assertTrue(all(c['verified'] for p in result for c in p['claims']))
    def test_model_audit(self):
        r=server.record('rag')
        evidence=[c for p in r['papers'] for c in p['claims']]
        with patch.object(models,'request',return_value={'choices':[{'message':{'content':'[1]'}}]}):
            answers=research.audit(models.current(),r['review'],evidence)
            self.assertEqual(answers,[r['review'][1]])
    def test_control(self):
        control=research.Control(dict(status='working'))
        self.assertEqual(control.set('pause'),'paused')
        self.assertEqual(control.set('resume'),'working')
        control.set('cancel')
        with self.assertRaises(research.Stopped):control.commit()
    def test_keychain_opt_in(self):
        with patch.object(models,'_session',None),patch.object(models.keychain,'access',return_value='fake-test-key') as access:
            b=dict(name=models.CHOICES[0],action='save',key='fake-test-key')
            models.settings(b)
            access.assert_not_called()
            models.settings(dict(b,remember=True))
            access.assert_called_once_with('save','fake-test-key')
            self.assertNotIn('fake-test-key',json.dumps(models.settings({'name':b['name'],'action':'load'})))
            models.settings({'action':'forget'})
            access.assert_called_with('forget')
    def test_import(self):
        with tempfile.TemporaryDirectory() as t:
            dummy=dict(id='1-A',title='PDF',source='Zotero',authors=[],files=[agent.CACHE/'2005.11401.pdf'])
            with patch.object(zotero_local,'snapshot',return_value=[dummy]),patch.object(zotero_local,'CACHE',Path(t)):
                p=zotero_local.selected(['1-A'])[0]
                self.assertTrue((Path(t)/p['local']).exists())
                self.assertNotIn('files',p)
    def test_usage(self):
        with patch.dict('os.environ',dict(PAPER_INPUT_PER_MILLION='1',PAPER_OUTPUT_PER_MILLION='3')):
            result=research.usage(dict(calls=2,measured=2,input=500,output=500))
            self.assertEqual(result['estimate'],.002)


class ResearchFlowTests(unittest.TestCase):
    def test_selection_releases_worker_and_only_reads_confirmed_papers(self):
        first, second=sources.library()[:2]
        with patch.object(server,'JOBS',{'test':{'status':'working','trace':[]}}), \
             patch.object(server,'CONTROLS',{}), patch.object(server,'PENDING',{}), \
             patch.object(research,'discover',return_value=[dict(first,discovery='关键词检索'),
                                                         dict(second,discovery='参考文献')]), \
             patch.object(server,'run') as run, patch.object(server.POOL,'submit') as submit:
            state=server.JOBS['test']
            server.CONTROLS['test']=research.Control(state)
            server.job('test',dict(source='综合检索',topic='主题',n=1,deep=True,confirm=True),models.current())
            self.assertEqual(state['status'],'selecting')
            self.assertEqual(len(state['candidates']),2)
            run.assert_not_called()
            with self.assertRaises(ValueError):server.confirm_selection('test',[0,1])
            server.confirm_selection('test',[1])
            self.assertEqual(state['status'],'working')
            self.assertEqual(submit.call_args.args[-1][0][0]['title'],second['title'])
            with self.assertRaises(ValueError):server.confirm_selection('test',[0])

    def test_critique_revise_checks_revision(self):
        ev=[dict(id='P1-E1',paper=1,quote='Reported 80% on task A.')]
        draft=[dict(text='所有任务为 80%',refs=['P1-E1'])]
        config=models.Config('test',models.DEEPSEEK,'mock')
        checks=[dict(passed=[],issues=[dict(index=0,reason='只有 A')]),
                dict(passed=[0],issues=[])]
        with patch.object(models,'structured',side_effect=checks) as check, \
             patch.object(models,'synthesize',return_value=[dict(text='任务 A 为 80%',refs=['P1-E1'])]):
            result=research.critique_revise(config,'topic',draft,ev,lambda:None,lambda *a:None)
        self.assertEqual(result[0]['text'],'任务 A 为 80%')
        self.assertEqual(check.call_count,2)


class LibraryRemovalTests(unittest.TestCase):
    def test_remove_and_restore_keep_report_and_index(self):
        import knowledge

        report=server.record('rag')
        paper=report['papers'][0]
        key=paper['key']
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(knowledge,'DATABASE',Path(directory)/'library.sqlite'), \
             patch.object(server.INDEX,'submit'):
            with knowledge.connect() as con:
                con.execute('INSERT INTO docs VALUES(?,?,?,?,?,?,?,?)',
                            (key,'fixture',paper['title'],'rag',0,1,None,1))
                con.execute('INSERT INTO segments VALUES(?,?,?,?,?)',
                            (key,1,'摘要','引用内容',b'fixture'))
            original=(server.OUT/'rag'/'run.json').read_bytes()
            removed=server.update_library('remove',[key,key])
            self.assertNotIn(key,{item['key'] for item in removed['papers']})
            self.assertEqual([item['key'] for item in removed['libraryTrash']],[key])
            self.assertNotIn(key,knowledge.status()['keys'])
            self.assertEqual(knowledge.retrieve('引用',[key]),[])
            self.assertNotIn(key,{p['key'] for _,_,p in server.entries()})
            self.assertEqual((server.OUT/'rag'/'run.json').read_bytes(),original)
            with self.assertRaises(ValueError):
                server.update_library('restore',[key,'unknown-paper'])
            self.assertEqual(knowledge.removed_keys(),{key})
            restored=server.update_library('restore',[key])
            self.assertIn(key,{item['key'] for item in restored['papers']})
            self.assertIn(key,knowledge.status()['keys'])
            self.assertFalse(restored['libraryTrash'])

    def test_purge_clears_exclusive_files_and_all_historical_entries(self):
        import close_reading, knowledge
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            pdf=root/'pdf'
            pdf.mkdir()
            reading=root/'reading'
            reading.mkdir()
            unique=dict(key='first',title='First',authors=[],claims=[],source='本地 PDF',level='全文',local='unique.pdf',sha256='a'*64)
            shared=dict(unique,local='shared.pdf',sha256='b'*64)
            other=dict(shared,key='other',title='Other')
            def write_report(ident,papers):
                folder=root/ident
                folder.mkdir()
                report=dict(id=ident,query='test',created='2026-12-16',mode='本地摘录',source='本地 PDF',papers=papers)
                (folder/'run.json').write_text(json.dumps(report))
            write_report('original',[unique])
            write_report('duplicate',[shared])
            write_report('other',[other])
            for name in ('unique.pdf','shared.pdf'):
                (pdf/name).write_bytes(b'%PDF-test')
            for fingerprint in ('a'*64,'b'*64):
                (reading/(fingerprint+'.json')).write_text('fixture')
                (reading/(fingerprint+'.v2.json')).write_text('fixture')
            with patch.object(server,'OUT',root),patch.object(server,'CACHE',pdf),                  patch.object(close_reading,'DATA',root),patch.object(knowledge,'DATABASE',root/'index.db'):
                with knowledge.connect() as con:
                    con.execute('INSERT INTO docs VALUES(?,?,?,?,?,?,?,?)',('first','fixture','First','original',0,1,None,1))
                    con.execute('INSERT INTO segments VALUES(?,?,?,?,?)',('first',1,'摘要','证据',b'fixture'))
                with self.assertRaisesRegex(ValueError,'回收站'):
                    server.update_library('purge',['first'])
                server.update_library('remove',['first'])
                with patch.object(knowledge,'purge_paper_references',side_effect=OSError('simulated commit issue')):
                    with self.assertRaises(OSError):
                        server.update_library('purge',['first'])
                self.assertTrue((pdf/'unique.pdf').exists())
                self.assertEqual(knowledge.removed_keys(),{'first'})
                result=server.update_library('purge',['first'])
                self.assertFalse(result['libraryTrash'])
                self.assertEqual([p['key'] for p in result['papers']],['other'])
                self.assertFalse((pdf/'unique.pdf').exists())
                self.assertTrue((pdf/'shared.pdf').exists())
                self.assertEqual({p.name for p in reading.iterdir()},{'b'*64+'.json','b'*64+'.v2.json'})
                self.assertEqual(knowledge.purged_papers(),{('original','first'),('duplicate','first')})
                self.assertTrue(server.display_record(server.record('original'))['papers'][0]['purged'])
                self.assertEqual(server.record('original')['papers'][0]['local'],'unique.pdf')
                with knowledge.connect() as con:
                    self.assertEqual(con.execute('SELECT COUNT(*) FROM segments').fetchone()[0],0)
                with patch.object(knowledge,'chunks') as extract:
                    knowledge.build([('original',0,unique)],force=True)
                    extract.assert_not_called()
                write_report('reimported',[unique])
                self.assertIn('first',{p['key'] for p in server.catalog()['papers']})


class HistoryDeletionTests(unittest.TestCase):
    def test_delete_history_keeps_library_and_rebinds_index(self):
        import knowledge
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            report_directory=root/'old-report'
            report_directory.mkdir()
            current=root/'earlier-report'
            current.mkdir()
            paper=dict(key='p',title='Paper',authors=[],claims=[],source='本地 PDF',
                       level='全文',local='paper.pdf')
            trashed=dict(paper,key='trash',title='In trash',local='trash.pdf')
            purged=dict(paper,key='gone',title='Purged',local='gone.pdf')
            row=dict(query='Private report title',notes='Private notes',created='2026-12-16',
                     source='本地 PDF',mode='本地摘录',papers=[purged,paper,trashed])
            (report_directory/'run.json').write_text(json.dumps(dict(row,id='old-report')))
            (report_directory/'report.zip').write_bytes(b'report')
            (report_directory/'model-gaps.json').write_text('[]')
            (current/'run.json').write_text(json.dumps(dict(row,id='earlier-report',papers=[paper])))
            pdf=root/'pdf'
            pdf.mkdir()
            (pdf/'paper.pdf').write_bytes(b'%PDF-fixture')
            with patch.object(server,'OUT',root),patch.object(server,'CACHE',pdf), \
                 patch.object(knowledge,'DATABASE',root/'index.db'),patch.object(server.INDEX,'submit'):
                knowledge.purge_paper_references({('old-report','gone')},{'gone'})
                knowledge.update_removed_papers({'trash'},True)
                with knowledge.connect() as con:
                    con.execute('INSERT INTO docs VALUES(?,?,?,?,?,?,?,?)',
                                ('p','fixture','Paper','old-report',1,1,None,1))
                    con.execute('INSERT INTO segments VALUES(?,?,?,?,?)',('p',1,'摘要','证据',b'fixture'))
                    con.execute('INSERT INTO messages(scope,question,result) VALUES (?,?,?)',
                                ('p','问题',json.dumps({'refs':[{'origin':'old-report','idx':1,'key':'p'}]})))
                with self.assertRaises(ValueError):server.delete_history('rag')
                with patch.object(knowledge,'delete_run',side_effect=OSError('simulated transaction failure')):
                    with self.assertRaises(OSError):server.delete_history('old-report')
                self.assertTrue((report_directory/'report.zip').exists())
                self.assertFalse(server.delete_history('old-report')['cleanupPending'])
                self.assertFalse(report_directory.exists())
                with self.assertRaises(FileNotFoundError):server.record('old-report')
                self.assertTrue((pdf/'paper.pdf').is_file())
                catalog=server.catalog()
                self.assertEqual([r['id'] for r in catalog['runs']],['earlier-report'])
                self.assertEqual([p['key'] for p in catalog['papers']],['p'])
                self.assertEqual([p['key'] for p in catalog['libraryTrash']],['trash'])
                saved=server.record(catalog['papers'][0]['run'])
                self.assertTrue(saved['libraryOnly'])
                self.assertNotIn('notes',saved)
                self.assertEqual(saved['papers'],[paper])
                with knowledge.connect() as con:
                    indexed=con.execute('SELECT origin,idx FROM docs WHERE key=?',('p',)).fetchone()
                    self.assertEqual(tuple(indexed),(saved['id'],0))
                    self.assertEqual(con.execute('SELECT content FROM segments').fetchone()[0],'证据')
                self.assertEqual(knowledge.history('p')[0]['refs'][0]['origin'],saved['id'])
                with patch.object(knowledge,'chunks') as extract:
                    knowledge.build([('old-report',1,paper)],force=True)
                    extract.assert_not_called()
                self.assertFalse(server.delete_history('old-report')['cleanupPending'])
                server.update_library('remove',['p'])
                server.update_library('purge',['p','trash'])
                self.assertFalse((pdf/'paper.pdf').exists())
                self.assertFalse(knowledge.saved_papers())
