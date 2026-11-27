"""Isolated tests: python -m unittest -v. No demo database is modified."""
import os
import tempfile
import unittest
from pathlib import Path
import database
from grade_manager import GradeManager, GRADE_CONVERSION
from grade_calculator import GradeCalculator
from transcript_generator import TranscriptGenerator
_import_dir=tempfile.TemporaryDirectory()
_original_db=database.DATABASE_FILE
database.DATABASE_FILE=os.path.join(_import_dir.name,'app.db')
from app import app, transcript_gen
database.DATABASE_FILE=_original_db

class IsolatedCase(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old_db=database.DATABASE_FILE
        self.old_output=transcript_gen.output_dir
        database.DATABASE_FILE=os.path.join(self.tmp.name,'test.db')
        transcript_gen.output_dir=self.tmp.name
        database.init_database()
        with database.get_connection() as conn:
            conn.execute("INSERT INTO students(nim,name,program_study,batch_year) VALUES ('S1','Mahasiswa Uji','Informatika',2026)")
            for code,sks in [('MK1',3),('MK2',2),('MK3',4),('MK4',1)]:
                conn.execute('INSERT INTO courses(course_code,course_name,sks) VALUES (?,?,?)',(code,'Mata Kuliah '+code,sks))
        self.client=app.test_client()
    def tearDown(self):
        database.DATABASE_FILE=self.old_db
        transcript_gen.output_dir=self.old_output
        self.tmp.cleanup()
    def grade(self,code,sem,letter,presence=90,actor='Dosen Uji',reason='Koreksi penilaian'):
        ok,msg=GradeManager.input_grade('S1',code,sem,letter,presence,actor,reason)
        self.assertTrue(ok,msg)

class TestIPK(IsolatedCase): pass
IPK_CASES={
 'empty':([],0.),
 'all_a':([('MK1',1,'A'),('MK2',1,'A'),('MK3',2,'A')],4.),
 'all_b':([('MK1',1,'B'),('MK2',2,'B')],3.),
 'all_c':([('MK1',1,'C'),('MK3',2,'C')],2.),
 'd_passes':([('MK1',1,'D')],1.),
 'all_e':([('MK1',1,'E'),('MK2',2,'E')],0.),
 'e_excluded':([('MK1',1,'A'),('MK2',1,'E')],4.),
 'weighted':([('MK1',1,'A'),('MK2',1,'B')],3.6),
 'different_semesters':([('MK1',1,'B'),('MK3',2,'A')],3.57),
 'retake_improves':([('MK1',1,'C'),('MK1',2,'A'),('MK2',2,'B')],3.6),
 'retake_declines':([('MK1',1,'A'),('MK1',2,'C'),('MK2',2,'B')],3.6),
 'retake_equal':([('MK1',1,'B'),('MK1',2,'B'),('MK2',2,'A')],3.4),
 'retake_failed_to_pass':([('MK1',1,'E'),('MK1',2,'D')],1.),
 'retake_pass_to_failed':([('MK1',1,'B'),('MK1',2,'E')],3.),
 'three_attempts':([('MK1',1,'C'),('MK1',2,'A'),('MK1',3,'B')],4.),
 'two_repeated_courses':([('MK1',1,'D'),('MK1',2,'B'),('MK2',1,'C'),('MK2',2,'A')],3.4),
 'rounding':([('MK1',1,'A'),('MK3',1,'B')],3.43),
 'd_weighted':([('MK1',1,'D'),('MK2',2,'A')],2.2)}
def make_case(rows,expected):
    def test(self):
        for row in rows:self.grade(*row)
        self.assertEqual(GradeCalculator.calculate_ipk('S1'),expected)
    return test
for name,(rows,expected) in IPK_CASES.items():setattr(TestIPK,'test_'+name,make_case(rows,expected))

class TestCalculations(IsolatedCase):
    def test_ips_filters_semester(self):
        self.grade('MK1',1,'B');self.grade('MK1',2,'A')
        self.assertEqual(GradeCalculator.calculate_ips('S1',1),3.)
        self.assertEqual(GradeCalculator.calculate_ips('S1',2),4.)
    def test_ips_empty(self):self.assertEqual(GradeCalculator.calculate_ips('S1',1),0.)
    def test_ips_excludes_failed(self):
        self.grade('MK1',1,'A');self.grade('MK2',1,'E')
        self.assertEqual(GradeCalculator.calculate_ips('S1',1),4.)
    def test_unique_sks_keeps_history(self):
        self.grade('MK1',1,'C');self.grade('MK1',2,'A');self.grade('MK2',2,'B')
        t=GradeCalculator.get_transcript('S1')
        self.assertEqual(t['total_sks'],5)
        self.assertEqual(sum(len(s['courses']) for s in t['semesters']),3)
        self.assertEqual(t['ipk'],3.6)
    def test_failed_excluded_sks(self):
        self.grade('MK1',1,'E');self.assertEqual(GradeCalculator.get_transcript('S1')['total_sks'],0)
    def test_predicate_boundaries(self):
        for v,label in [(3.5,'Cum Laude'),(3.49,'Sangat Memuaskan'),(3.,'Sangat Memuaskan'),(2.99,'Memuaskan'),(2.75,'Memuaskan'),(2.,'Cukup'),(1.99,'Kurang')]:
            with self.subTest(v=v):self.assertEqual(GradeCalculator.get_graduation_predicate(v),label)
    def test_missing_student(self):self.assertEqual(GradeCalculator.get_transcript('missing'),{})

class TestAuditValidation(IsolatedCase):
    def test_conversion(self):self.assertEqual(GRADE_CONVERSION,{'A':4.,'B':3.,'C':2.,'D':1.,'E':0.})
    def test_attendance_boundaries(self):
        for v,expected in [(74.99,False),(75,True),(100,True),(101,False),(-1,False),(float('nan'),False),(float('inf'),False)]:
            with self.subTest(v=v):self.assertEqual(GradeManager.validate_input('S1','MK1','A',v,1)[0],expected)
    def test_invalid_letter(self):self.assertFalse(GradeManager.validate_input('S1','MK1','F',80,1)[0])
    def test_invalid_semester(self):self.assertFalse(GradeManager.validate_input('S1','MK1','A',80,0)[0])
    def test_low_presence_not_saved(self):
        self.assertFalse(GradeManager.input_grade('S1','MK1',1,'A',70,'Dosen','')[0])
        self.assertEqual(GradeManager.get_all_grades_for_student('S1'),[])
    def test_actor_required(self):self.assertFalse(GradeManager.input_grade('S1','MK1',1,'A',90)[0])
    def test_reason_required_unchanged(self):
        self.grade('MK1',1,'B')
        self.assertFalse(GradeManager.input_grade('S1','MK1',1,'A',90,'Bu Ina','')[0])
        self.assertEqual(GradeManager.get_grade('S1','MK1',1)['letter_grade'],'B')
        self.assertEqual(GradeManager.get_grade_history('S1'),[])
    def test_audit_values_actor_reason_time(self):
        self.grade('MK1',1,'B');self.grade('MK1',1,'A',actor='Bu Ina',reason='Revisi UAS')
        h=GradeManager.get_grade_history('S1');self.assertEqual(len(h),1)
        self.assertEqual((h[0]['old_value'],h[0]['new_value'],h[0]['changed_by'],h[0]['reason']),('B','A','Bu Ina','Revisi UAS'))
        self.assertTrue(h[0]['changed_at'])
    def test_direct_sql_trigger(self):
        self.grade('MK1',1,'B')
        with database.get_connection() as c:c.execute("UPDATE grades SET letter_grade='A',numeric_grade=4 WHERE nim='S1'")
        h=GradeManager.get_grade_history('S1');self.assertEqual(len(h),1);self.assertIn('SQL/manual',h[0]['changed_by'])
    def test_context_reset(self):
        self.grade('MK1',1,'B');self.grade('MK1',1,'A',actor='Bu Ina')
        with database.get_connection() as c:c.execute("UPDATE grades SET letter_grade='C',numeric_grade=2 WHERE nim='S1'")
        self.assertEqual({h['changed_by'] for h in GradeManager.get_grade_history('S1')},{'Bu Ina','SQL/manual (identitas tidak tersedia)'})
    def test_multiple_updates(self):
        self.grade('MK1',1,'D');self.grade('MK1',1,'C');self.grade('MK1',1,'B')
        self.assertEqual(len(GradeManager.get_grade_history('S1')),2)
    def test_foreign_key_rejection(self):self.assertFalse(GradeManager.input_grade('S1','UNKNOWN',1,'A',90,'Dosen','')[0])
    def test_migration_preserves_history(self):
        self.grade('MK1',1,'B');self.grade('MK1',1,'A');database.init_database()
        self.assertEqual(len(GradeManager.get_grade_history('S1')),1)

class TestWebPDF(IsolatedCase):
    def test_pages(self):
        for u in ['/','/grades','/transcript','/analytics','/audit-trail']:
            with self.subTest(u=u):self.assertEqual(self.client.get(u).status_code,200)
    def test_api_input_updates_ipk(self):
        r=self.client.post('/api/grade',json=dict(nim='S1',course_code='MK1',semester=1,letter_grade='A',presence_percentage=90,changed_by='Bu Ina'))
        self.assertEqual(r.status_code,200);self.assertEqual(r.json['ipk'],4.)
        self.assertEqual(self.client.get('/api/calculator/ipk/S1').json['ipk'],4.)
    def test_api_missing_fields(self):self.assertEqual(self.client.post('/api/grade',json={}).status_code,400)
    def test_api_low_presence(self):
        r=self.client.post('/api/grade',json=dict(nim='S1',course_code='MK1',semester=1,letter_grade='A',presence_percentage=74,changed_by='Bu Ina'))
        self.assertEqual(r.status_code,400)
    def test_api_edit_audit(self):
        self.grade('MK1',1,'B')
        r=self.client.post('/api/grade',json=dict(nim='S1',course_code='MK1',semester=1,letter_grade='A',presence_percentage=90,changed_by='Pak Budi',reason='Koreksi'))
        self.assertEqual(r.status_code,200);self.assertEqual(r.json['ipk'],4.)
        self.assertEqual(self.client.get('/api/audit-trail/S1').json[0]['changed_by'],'Pak Budi')
    def test_pdf_download(self):
        self.grade('MK1',1,'A');r=self.client.get('/download-transcript/S1')
        self.assertEqual(r.status_code,200);self.assertEqual(r.mimetype,'application/pdf')
        self.assertTrue(r.data.startswith(b'%PDF-'));self.assertTrue(r.data.rstrip().endswith(b'%%EOF'))
        self.assertIn('attachment',r.headers['Content-Disposition']);r.close()
    def test_pdf_empty(self):self.assertTrue(Path(TranscriptGenerator(self.tmp.name).generate_transcript('S1')).read_bytes().startswith(b'%PDF-'))
    def test_html_logo_mutu_summary(self):
        self.grade('MK1',1,'A');r=self.client.get('/transcript/official/S1');self.assertEqual(r.status_code,200)
        for text in ['<svg','TRANSKRIP AKADEMIK','Mahasiswa Uji','12.00','4.00','Cum Laude','Dekan']:self.assertIn(text,r.get_data(as_text=True))
    def test_html_escape(self):
        with database.get_connection() as c:c.execute("UPDATE students SET name='<script>alert(1)</script>' WHERE nim='S1'")
        html=self.client.get('/transcript/official/S1').get_data(as_text=True)
        self.assertNotIn('<script>alert(1)</script>',html);self.assertIn('&lt;script&gt;',html)
    def test_missing_transcript_404(self):
        for u in ['/transcript/official/unknown','/download-transcript/unknown','/api/transcript/unknown']:self.assertEqual(self.client.get(u).status_code,404)
    def test_long_course_pdf(self):
        with database.get_connection() as c:c.execute('UPDATE courses SET course_name=? WHERE course_code=?',('Nama panjang '*30,'MK1'))
        self.grade('MK1',1,'A');self.assertTrue(Path(TranscriptGenerator(self.tmp.name).generate_transcript('S1')).exists())

if __name__=='__main__':unittest.main(verbosity=2)
