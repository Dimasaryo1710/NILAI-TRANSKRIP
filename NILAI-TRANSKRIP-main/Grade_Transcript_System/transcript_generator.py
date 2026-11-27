"""ReportLab PDF and printable Jinja HTML, sharing the same transcript data."""
from datetime import datetime
from pathlib import Path
from html import escape
import os
from jinja2 import Environment, FileSystemLoader, select_autoescape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, KeepTogether
from reportlab.graphics.shapes import Drawing, Circle, Line, Rect, String
from grade_calculator import GradeCalculator
from grade_manager import GradeManager

BASE = Path(__file__).resolve().parent

class TranscriptGenerator:
    def __init__(self, output_dir=None):
        self.output_dir = str(output_dir or BASE / 'transcripts')
        Path(self.output_dir).mkdir(parents=True, exist_ok=True)

    def _data(self, nim):
        transcript = GradeCalculator.get_transcript(nim)
        if not transcript:
            raise ValueError(f'Mahasiswa {nim} tidak ditemukan')
        for semester in transcript['semesters']:
            for course in semester['courses']:
                course['mutu'] = course['sks'] * course['numeric_grade']
                course['passed'] = GradeManager.is_passed(course['numeric_grade'])
        return dict(transcript=transcript,
                    campus=os.environ.get('CAMPUS_NAME', 'UNIVERSITAS CONTOH'),
                    faculty=os.environ.get('FACULTY_NAME', 'FAKULTAS TEKNOLOGI INFORMASI'),
                    dean=os.environ.get('DEAN_NAME', 'Nama Dekan'),
                    printed_at=datetime.now().strftime('%d-%m-%Y %H:%M'),
                    logo_svg=(BASE / 'static/logo.svg').read_text())

    def render_html(self, nim):
        env = Environment(loader=FileSystemLoader(str(BASE / 'templates')),
                          autoescape=select_autoescape(['html']))
        return env.get_template('transcript_official.html').render(**self._data(nim))

    @staticmethod
    def _logo():
        """Generic sample academic emblem; replace with the campus identity."""
        d = Drawing(54, 54)
        d.add(Circle(27, 27, 25, strokeColor=colors.HexColor('#17324f'), fillColor=None, strokeWidth=2))
        d.add(Rect(12, 17, 30, 19, strokeColor=colors.HexColor('#17324f'), fillColor=None))
        d.add(Line(27, 17, 27, 36, strokeColor=colors.HexColor('#17324f')))
        d.add(String(27, 39, 'AKADEMIK', textAnchor='middle', fontSize=6))
        return d

    def generate_transcript(self, nim, filename=None):
        ctx = self._data(nim)
        t, student = ctx['transcript'], ctx['transcript']['student']
        filename = Path(filename or f'Transcript_{nim}_{datetime.now():%Y%m%d_%H%M%S}.pdf').name
        filepath = str(Path(self.output_dir) / filename)
        styles = getSampleStyleSheet()
        styles.add(ParagraphStyle(name='TranscriptTitle', fontSize=16, leading=22, alignment=1, spaceAfter=12))
        styles.add(ParagraphStyle(name='TranscriptSmall', fontSize=8, leading=11))
        def para(value, style='Normal'):
            return Paragraph(escape(str(value)), styles[style])
        doc = SimpleDocTemplate(filepath, pagesize=A4, leftMargin=42, rightMargin=42,
                                topMargin=35, bottomMargin=42)
        width = A4[0] - 84
        story = [Table([[self._logo(), Paragraph(f'<b>{escape(ctx["campus"])}</b><br/>{escape(ctx["faculty"])}', styles['Normal'])]],
                       colWidths=[68, width-68]), Spacer(1, 12),
                 para('TRANSKRIP AKADEMIK', 'TranscriptTitle')]
        biodata = [['NIM', student['nim']], ['Nama', student['name']],
                   ['Program Studi', student['program_study']], ['Angkatan', student['batch_year']]]
        story.append(Table([[para(k), para(v)] for k,v in biodata], colWidths=[105,width-105]))
        story.append(Spacer(1,16))
        for sem in t['semesters']:
            story.append(para(f'SEMESTER {sem["semester"]} | IPS {sem["ips"]:.2f}', 'Heading3'))
            rows = [['Kode MK','Nama Mata Kuliah','SKS','Nilai','Mutu','Status']]
            for c in sem['courses']:
                rows.append([para(c['course_code'],'TranscriptSmall'),para(c['course_name'],'TranscriptSmall'),
                             str(c['sks']),c['letter_grade'],f'{c["mutu"]:.2f}', 'Lulus' if c['passed'] else 'Tidak lulus'])
            rows.append(['','SKS lulus semester',str(sem['total_sks']),'','',''])
            table=Table(rows,colWidths=[68,width-258,32,36,44,78],repeatRows=1,hAlign='LEFT')
            table.setStyle(TableStyle([
                ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#17324f')),
                ('TEXTCOLOR',(0,0),(-1,0),colors.white),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),
                ('FONTSIZE',(0,0),(-1,-1),8),('LEADING',(0,0),(-1,-1),11),
                ('VALIGN',(0,0),(-1,-1),'TOP'),('ALIGN',(2,0),(-1,-1),'CENTER'),
                ('GRID',(0,0),(-1,-1),0.4,colors.HexColor('#b8c3ce')),
                ('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7),
                ('BACKGROUND',(0,-1),(-1,-1),colors.HexColor('#edf2f7'))]))
            story.extend([table,Spacer(1,12)])
        summary=[para('RINGKASAN AKADEMIK','Heading3'),
                 para(f'Total SKS lulus (MK unik): {t["total_sks"]} | IPK: {t["ipk"]:.2f}'),
                 para(f'Predikat: {t["graduation_predicate"]}'),Spacer(1,10),
                 para('Mutu = SKS x bobot nilai. A=4, B=3, C=2, D=1, E=0. Lulus minimal D. MK ulang dihitung satu kali dengan nilai tertinggi untuk IPK dan total SKS.','TranscriptSmall'),
                 Spacer(1,18),para('Mengetahui, Dekan Fakultas'),Spacer(1,45),para(ctx['dean']),
                 Spacer(1,12),para('Logo dan identitas kampus adalah contoh; sesuaikan sebelum penggunaan resmi.','TranscriptSmall')]
        story.append(KeepTogether(summary))
        def footer(canvas, document):
            canvas.saveState()
            canvas.setFont('Helvetica',8)
            canvas.drawString(42,24,f'Dicetak: {ctx["printed_at"]}')
            canvas.drawRightString(A4[0]-42,24,f'Halaman {document.page}')
            canvas.restoreState()
        doc.build(story,onFirstPage=footer,onLaterPages=footer)
        return filepath
