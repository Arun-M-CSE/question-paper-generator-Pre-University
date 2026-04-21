import streamlit as st
import streamlit.components.v1 as components
import os
import json
import random
import time
import re
import io
from datetime import datetime
from io import BytesIO
from dotenv import load_dotenv

# Initialize optional dependencies as None globally
plt = None
Document = None
PyPDF2 = None
docx = None
# Load environment variables
load_dotenv()

# Set page config with dark theme
st.set_page_config(
    page_title="Question Paper Generator",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for dark theme
st.markdown("""
    <style>
    .stApp {
        background-color: #0e1117;
        color: #fafafa;
        --credit-left: 1rem;
    }
    .stButton>button {
        background-color: #1f77b4;
        color: white;
        border-radius: 5px;
        padding: 10px 24px;
        font-size: 16px;
    }
    .stButton>button:hover {
        background-color: #145a8a;
    }
    .success-box {
        padding: 20px;
        background-color: #1e3a1e;
        border-left: 5px solid #4caf50;
        border-radius: 5px;
        margin: 10px 0;
    }
    .question-box {
        padding: 15px;
        background-color: #1a1a2e;
        border-radius: 5px;
        margin: 10px 0;
        border-left: 3px solid #4a90e2;
    }
    .section-header {
        background-color: #2d2d44;
        padding: 10px;
        border-radius: 5px;
        margin: 15px 0;
        font-size: 20px;
        font-weight: bold;
        color: #4a90e2;
    }

    /* Keep sidebar controls above custom UI layers */
    [data-testid="collapsedControl"],
    [data-testid="collapsedControl"] button,
    [data-testid="stSidebarCollapseButton"],
    section[data-testid="stSidebar"] button[aria-label="Close sidebar"] {
        position: relative !important;
        z-index: 10050 !important;
    }

    section[data-testid="stSidebar"] {
        z-index: 10040 !important;
    }

    /* Hide Streamlit Cloud top-right action icons with fallback selectors */
    [data-testid="stToolbarActions"],
    button[title="Share this app"],
    button[title="Star this app"],
    button[title="Edit in Community Cloud"],
    a[title="View source on GitHub"],
    button[title="Main menu"] {
        display: none !important;
    }

    /* Keep sidebar expand/collapse controls always visible */
    [data-testid="stExpandSidebarButton"],
    [data-testid="stSidebarCollapseButton"] {
        display: inline-flex !important;
        visibility: visible !important;
        opacity: 1 !important;
        z-index: 10055 !important;
    }

    .bottom-credit-card {
        position: fixed;
        left: var(--credit-left);
        bottom: 1rem;
        z-index: 10045;
        max-width: min(430px, calc(100vw - 2rem));
        padding: 14px 18px;
        border-radius: 10px;
        border-left: 4px solid #4a90e2;
        border: 1px solid #2f3b52;
        background: rgba(20, 24, 33, 0.92);
        box-shadow: 0 6px 18px rgba(0, 0, 0, 0.35);
        color: #fafafa;
        line-height: 1.45;
        font-size: 1rem;
        transition: left 0.22s ease;
        pointer-events: none;
    }

    @supports selector(.stApp:has(section[data-testid="stSidebar"][aria-expanded="true"])) {
        .stApp:has(section[data-testid="stSidebar"][aria-expanded="true"]) {
            --credit-left: 19.5rem;
        }
    }

    /* Fallback that does not depend on :has() support */
    section[data-testid="stSidebar"][aria-expanded="true"] + div .bottom-credit-card {
        left: 19.5rem !important;
    }

    section[data-testid="stSidebar"][aria-expanded="false"] + div .bottom-credit-card {
        left: 1rem !important;
    }

    @media (max-width: 991px) {
        .bottom-credit-card {
            left: 0.75rem !important;
            bottom: 0.75rem;
            max-width: calc(100vw - 1.5rem);
        }
    }
    </style>
""", unsafe_allow_html=True)

# Question generation modules imported inside functions to speed up startup

# For backward compatibility with function names used in main
def generate_descriptive_questions(units, difficulty, num_questions, question_types, course_outcomes=None, progress_bar=None):
    if num_questions == 8:  # 6-mark questions
        return generate_six_mark_questions(units, difficulty, num_questions, question_types, course_outcomes, progress_bar)
    elif num_questions == 10:  # 12-mark questions
        return generate_twelve_mark_questions(units, difficulty, num_questions, question_types, course_outcomes, progress_bar)
    else:
        # Default to 6 marks if not specified
        return generate_six_mark_questions(units, difficulty, num_questions, question_types, course_outcomes, progress_bar)

# History files
ONE_MARKS_HISTORY = "generated_questions_history.json"
SIX_MARKS_HISTORY = "generated_six_marks_history.json"
TWELVE_MARKS_HISTORY = "generated_twelve_marks_history.json"

def extract_text_from_file(uploaded_file):
    """Extract text from uploaded file (txt, pdf, docx)"""
    # Lazy imports for better startup performance
    import PyPDF2
    import docx
    
    try:
        file_type = uploaded_file.name.split('.')[-1].lower()
        
        if file_type == 'txt':
            return uploaded_file.read().decode('utf-8')
        
        elif file_type == 'pdf':
            pdf_reader = PyPDF2.PdfReader(uploaded_file)
            text = ""
            for page in pdf_reader.pages:
                text += page.extract_text()
            return text
        
        elif file_type in ['docx', 'doc']:
            doc = docx.Document(uploaded_file)
            text = ""
            for paragraph in doc.paragraphs:
                text += paragraph.text + "\n"
            return text
        
        else:
            st.error("Unsupported file format. Please upload .txt, .pdf, or .docx file.")
            return None
    except Exception as e:
        st.error(f"Error reading file: {e}")
        return None

def analyze_syllabus(syllabus_content):
    """
    Analyze the syllabus content to extract course outcomes and units.
    This function identifies course outcomes (COs) and maps them to Bloom's taxonomy levels.
    """
    course_outcomes = {}
    units = {}
    
    # 1. Try to extract Course Outcomes
    try:
        # Look for course outcomes section using flexible patterns
        co_section_pattern = r'(?i)(?:course\s*outcomes|cos:).*?(?=\n\s*(?:mapping|po|credits|unit|text|reference|books|total\s+hours|\d+\s+h))'
        
        # Find the start of course outcomes section
        co_match = re.search(co_section_pattern, syllabus_content, re.IGNORECASE | re.DOTALL)
        co_text = ""
        
        if co_match:
            co_start = co_match.start()
            remaining = syllabus_content[co_start:]
            
            # Find where it ends
            end_patterns = [r'(?i)\n\s*mapping', r'(?i)\n\s*UNIT\s+I', r'(?i)\n\s*PO\d+']
            end_pos = len(remaining)
            for p in end_patterns:
                m = re.search(p, remaining)
                if m and m.start() < end_pos:
                    end_pos = m.start()
            
            co_text = remaining[:end_pos]
        else:
            # Fallback: look for CO1 and extract from there
            co_start_match = re.search(r'(?i)CO1\s+', syllabus_content)
            if co_start_match:
                co_start = co_start_match.start()
                co_text = syllabus_content[co_start:]
        
        if co_text:
            # Pattern to find COs with their descriptions and bloom levels
            co_pattern = r'(CO\d+)[\s:]+(.*?)(?:\((?:Level\s*)?([1-6])\)|\[(?:Level\s*)?([1-6])\]|\(([Ll][1-6])\)|\[([Ll][1-6])\]|[L]([1-6]))(?=\s+CO\d+|\s*[\n\r]|$)'
            matches = re.findall(co_pattern, co_text, re.IGNORECASE | re.DOTALL)
            
            for match in matches:
                co_num = match[0].upper()
                description = match[1].strip().rstrip('.,;')
                bloom_level = None
                for group in match[2:]:
                    if group:
                        bloom_level = group.upper()
                        if not bloom_level.startswith('L'):
                            bloom_level = f'L{bloom_level}'
                        break
                
                if not bloom_level:
                    bloom_level = 'L2'
                    
                course_outcomes[co_num] = {
                    'description': description,
                    'level': bloom_level
                }
    except Exception as e:
        print(f"Error extracting COs: {str(e)}")

    # Fallback for COs if none found
    if not course_outcomes:
        course_outcomes = {
            'CO1': {'description': 'Basic understanding', 'level': 'L2'},
            'CO2': {'description': 'Application', 'level': 'L3'},
            'CO3': {'description': 'Analysis', 'level': 'L4'},
            'CO4': {'description': 'Evaluation', 'level': 'L5'},
            'CO5': {'description': 'Synthesis', 'level': 'L6'}
        }

    # 2. Extract Units
    try:
        # Extract units with their detailed content
        # New robust approach: Find all unit headers first, then slice content between them
        header_regex = r'UNIT[\s\-\.\:\–\—]*[IVXLCDM\d]+\b[^\n]*'
        headers = list(re.finditer(header_regex, syllabus_content, re.IGNORECASE))
        
        if headers:
            for i in range(len(headers)):
                start = headers[i].end()
                # Content ends where the next header starts or at the end of text
                end = headers[i+1].start() if i+1 < len(headers) else len(syllabus_content)
                
                header_text = headers[i].group(0).strip()
                # Normalize header text
                unit_name = re.sub(r'\s+', ' ', header_text)
                
                content = syllabus_content[start:end]
                # Clean up content by splitting at stop-words
                content_parts = re.split(r'\n\s*(?:COURSE\s+OUTCOMES|Mapping|REFERENCES|REFERENCE|TEXT|Total\s*Hours)', content, flags=re.IGNORECASE)
                content = content_parts[0]
                
                cleaned_content = re.sub(r'\s+', ' ', content.strip())
                if cleaned_content:
                    units[unit_name] = cleaned_content
        else:
            # Fallback if no UNIT headers found: split the text into 5 logical parts
            # First, clean the text from Course Outcomes section if possible
            main_text = syllabus_content
            co_match = re.search(r'(?i)(?:course\s*outcomes|cos:)', syllabus_content)
            if co_match:
                main_text = syllabus_content[:co_match.start()]
            
            # Remove redundant whitespace
            main_text = re.sub(r'\s+', ' ', main_text).strip()
            
            if len(main_text) > 50:
                # Divide into 5 chunks
                chunk_size = len(main_text) // 5
                for i in range(5):
                    start = i * chunk_size
                    end = (i + 1) * chunk_size if i < 4 else len(main_text)
                    units[f"Unit {i+1}"] = main_text[start:end].strip()
            else:
                # Too small, just one unit
                units["Unit 1"] = main_text if main_text else "Syllabus content"

    except Exception as e:
        print(f"Error extracting units: {str(e)}")

    return {
        'units': units,
        'course_outcomes': course_outcomes
    }


def load_question_history(file_path):
    """Load question history from file"""
    if os.path.exists(file_path):
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {"questions": [], "count": 0}
    return {"questions": [], "count": 0}

def save_question_history(file_path, history):
    """Save question history to file"""
    try:
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(history, f, indent=2, ensure_ascii=False)
    except Exception as e:
        st.error(f"Error saving history: {e}")

def is_question_similar(new_question, existing_questions, similarity_threshold=0.65):
    """Check if question is similar to existing ones"""
    new_q_lower = new_question.lower()
    new_words = set(new_q_lower.split())
    
    for existing_q in existing_questions:
        existing_q_lower = existing_q.lower()
        existing_words = set(existing_q_lower.split())
        
        if len(new_words) > 0 and len(existing_words) > 0:
            intersection = new_words.intersection(existing_words)
            union = new_words.union(existing_words)
            similarity = len(intersection) / len(union)
            
            if similarity >= similarity_threshold:
                return True
    return False

def load_all_question_histories():
    """Load all question histories to check for duplicates"""
    all_questions = []
    
    for history_file in [ONE_MARKS_HISTORY, SIX_MARKS_HISTORY, TWELVE_MARKS_HISTORY]:
        if os.path.exists(history_file):
            try:
                with open(history_file, 'r', encoding='utf-8') as f:
                    history = json.load(f)
                    all_questions.extend([q.get("question", "") for q in history.get("questions", [])])
            except:
                pass
    
    return all_questions


def generate_pdf(mcq_questions, six_questions, twelve_questions, difficulty):
    """Generate PDF of the question paper with CO and BL information"""
    """Generate PDF of the question paper with CO and BL information representation"""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
    from reportlab.lib.enums import TA_CENTER
    
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    
    story = []
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Title'],
        fontSize=14,
        textColor='black',
        spaceAfter=10,
        alignment=TA_CENTER
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading1'],
        fontSize=14,
        textColor='black',
        spaceAfter=10,
        spaceBefore=10
    )
    
    question_style = ParagraphStyle(
        'QuestionStyle',
        parent=styles['Normal'],
        fontSize=10,
        spaceAfter=6,
        leftIndent=0
    )
    
    option_style = ParagraphStyle(
        'OptionStyle',
        parent=styles['Normal'],
        fontSize=9,
        spaceAfter=3,
        leftIndent=20
    )
    
    # Helper function to truncate text to 2 lines
    def truncate_to_lines(text, max_lines=2):
        return text.strip()
    
    # Use course outcomes from session state if available, otherwise use default
    course_outcomes = getattr(st.session_state, 'course_outcomes', {})
    
    # General function to determine CO and BL based on question content
    def get_co_bl_for_question(question_text, existing_co="", existing_bl=""):
        question_lower = question_text.lower()
        
        # Bloom's Keywords Mapping
        blooms_keywords = {
            'L1': ['define', 'list', 'identify', 'recall', 'name', 'state', 'label', 'write', 'recognize', 'match', 'memorize', 'what is'],
            'L2': ['explain', 'describe', 'summarize', 'interpret', 'classify', 'compare', 'discuss', 'illustrate', 'differentiate', 'paraphrase'],
            'L3': ['calculate', 'solve', 'demonstrate', 'use', 'implement', 'compute', 'simulate', 'apply', 'execute', 'operate'],
            'L4': ['analyze', 'compare', 'examine', 'differentiate', 'test', 'investigate', 'categorize', 'infer', 'distinguish', 'diagnose'],
            'L5': ['evaluate', 'justify', 'critique', 'validate', 'assess', 'recommend', 'defend', 'optimize', 'prioritize', 'verify'],
            'L6': ['design', 'develop', 'construct', 'formulate', 'propose', 'create', 'build', 'model', 'invent', 'plan', 'integrate']
        }

        # Step 1: Determine the best BL based on keywords in the question
        best_level = existing_bl if existing_bl in blooms_keywords else 'L2'
        
        # Keyword-based level detection
        detected_level = None
        for level, keywords in reversed(list(blooms_keywords.items())):
            if any(word in question_lower for word in keywords):
                detected_level = level
                break
        
        # If keywords strongly suggest a level, and it's different/higher than existing, use it for accuracy
        if detected_level:
            if not existing_bl or int(detected_level[1]) > int(existing_bl[1]):
                best_level = detected_level
        
        # Step 2: Map to the most appropriate Course Outcome
        best_co = existing_co if existing_co else "CO1"
        
        if course_outcomes:
            # First, try to find a CO that specifically mentions keywords in the question
            for co_code, co_details in course_outcomes.items():
                co_desc = co_details.get('description', '').lower()
                if any(word in question_lower for word in co_desc.split() if len(word) > 3):
                    best_co = co_code
                    # If this CO also matches our best_level, it's a perfect match
                    if co_details.get('level') == best_level:
                        return co_code, best_level
            
            # If no keyword match, find CO by level
            for co_code, co_details in course_outcomes.items():
                if co_details.get('level') == best_level:
                    return co_code, best_level
                    
            # Sequential fallback
            co_keys = list(course_outcomes.keys())
            lvl_num = int(best_level[1])
            idx = min(lvl_num - 1, len(co_keys) - 1)
            best_co = co_keys[idx]
            
        return best_co, best_level

    
    # Header
    story.append(Paragraph("QUESTION PAPER", title_style))
    story.append(Paragraph(f"Difficulty Level: {difficulty.upper()}", styles['Normal']))
    story.append(Paragraph(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", styles['Normal']))
    story.append(Spacer(1, 0.3*inch))
    
    # Section A: MCQs
    story.append(Paragraph("PART A - 10x1=10 Marks - Answer All Questions (MCQ)", heading_style))
    story.append(Spacer(1, 0.1*inch))
    
    for idx, q in enumerate(mcq_questions, 1):
        # Truncate question to 2 lines
        truncated_question = truncate_to_lines(q['question'])
        
        # Determine CO and BL for this question
        co, bl = get_co_bl_for_question(q.get('question', ''), q.get('co', ''), q.get('bl', ''))
        
        # Safely get options
        options = q.get('options', {})
        if isinstance(options, str):
            # Fallback if options is a string (e.g. from a failed parse)
            options = {"A": "Option A", "B": "Option B", "C": "Option C", "D": "Option D"}
            
        story.append(Paragraph(f"<b>Q{idx}. [{co}, {bl}]</b> {truncated_question}", question_style))
        story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;A) {options.get('A', 'N/A')}", option_style))
        story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;B) {options.get('B', 'N/A')}", option_style))
        story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;C) {options.get('C', 'N/A')}", option_style))
        story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;D) {options.get('D', 'N/A')}", option_style))
        story.append(Spacer(1, 0.15*inch))
    
    story.append(PageBreak())
    
    # Section B: Six marks
    story.append(Paragraph("PART B - 5x6=30 Marks - Answer ANY FIVE Questions (Descriptive)", heading_style))
    story.append(Spacer(1, 0.2*inch))
    
    for idx, q in enumerate(six_questions, 11):
        # Truncate question to 2 lines
        truncated_question = truncate_to_lines(q['question'])
        
        # Determine CO and BL for this question
        co, bl = get_co_bl_for_question(q.get('question', ''), q.get('co', ''), q.get('bl', ''))
        
        story.append(Paragraph(f"<b>Q{idx}. [{co}, {bl}]</b> {truncated_question} <b>(6 marks)</b>", question_style))
        story.append(Spacer(1, 0.15*inch))
    
    story.append(PageBreak())
    
    # Section C: Twelve marks
    story.append(Paragraph("PART C - 5x12=60 Marks - Answer ALL Questions (Descriptive)", heading_style))
    story.append(Spacer(1, 0.2*inch))
    
    for idx, q in enumerate(twelve_questions, 19):
        # Truncate question to 2 lines
        truncated_question = truncate_to_lines(q['question'])
        
        # Determine CO and BL for this question
        co, bl = get_co_bl_for_question(q.get('question', ''), q.get('co', ''), q.get('bl', ''))
        
        story.append(Paragraph(f"<b>Q{idx}. [{co}, {bl}]</b> {truncated_question} <b>(12 marks)</b>", question_style))
        
        # Add [OR] between pairs (19-20, 21-22, etc.)
        if idx % 2 != 0 and idx < 28:
            or_style = ParagraphStyle('OrStyle', parent=styles['Normal'], alignment=TA_CENTER, spaceBefore=4, spaceAfter=4)
            story.append(Paragraph("<b>[OR]</b>", or_style))
        else:
            story.append(Spacer(1, 0.15*inch))
    
    # Summary Page
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("ASSESSMENT ANALYSIS", heading_style))
    
    # Calculation
    co_marks = {f"CO{i}": 0 for i in range(1, 7)}
    bl_marks = {f"L{i}": 0 for i in range(1, 7)}
    for q in mcq_questions: co_marks[q.get('co', 'CO1')] += 1; bl_marks[q.get('bl', 'L2')] += 1
    for q in six_questions: co_marks[q.get('co', 'CO1')] += 6; bl_marks[q.get('bl', 'L2')] += 6
    for q in twelve_questions: co_marks[q.get('co', 'CO1')] += 12; bl_marks[q.get('bl', 'L2')] += 12
    
    # Add Tables
    from reportlab.platypus import Table, TableStyle
    from reportlab.lib import colors

    # 1. BL Table
    story.append(Paragraph("Bloom's Taxonomy Level Distribution", styles['Heading2']))
    bl_table_data = [["Level", "Marks"]] + [[k, v] for k, v in bl_marks.items() if v > 0]
    bl_tab = Table(bl_table_data, colWidths=[2*inch, 1*inch])
    bl_tab.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('GRID', (0,0), (-1,-1), 1, colors.black)
    ]))
    story.append(bl_tab)
    story.append(Spacer(1, 0.2*inch))

    # 2. CO Table
    story.append(Paragraph("Course Outcome Mark Distribution", styles['Heading2']))
    co_table_data = [["Outcome", "Marks"]] + [[k, v] for k, v in co_marks.items() if v > 0]
    co_tab = Table(co_table_data, colWidths=[2*inch, 1*inch])
    co_tab.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('GRID', (0,0), (-1,-1), 1, colors.black)
    ]))
    story.append(co_tab)
    story.append(Spacer(1, 0.3*inch))

    # Add Charts
    co_img, bl_img = create_distribution_charts(co_marks, bl_marks)
    from reportlab.platypus import Image
    if bl_img:
        story.append(Paragraph("Bloom's Level Distribution (Pie Chart)", styles['Heading2']))
        img = Image(bl_img, width=4.5*inch, height=4.5*inch)
        story.append(img)
    if co_img:
        story.append(Paragraph("Course Outcome Distribution (Bar Chart)", styles['Heading2']))
        img = Image(co_img, width=5*inch, height=3.5*inch)
        story.append(img)

    # Build PDF
    doc.build(story)
    buffer.seek(0)
    return buffer

def convert_doc_to_docx(doc_path):
    """Convert .doc to .docx using win32com if available (on Windows with Word installed)"""
    try:
        import win32com.client
        word = win32com.client.Dispatch('Word.Application')
        word.Visible = False
        abspath = os.path.abspath(doc_path)
        outpath = abspath.replace('.doc', '.docx')
        doc = word.Documents.Open(abspath)
        doc.SaveAs2(outpath, FileFormat=16) # 16 is wdFormatXMLDocument (.docx)
        doc.Close()
        word.Quit()
        return outpath
    except Exception as e:
        print(f"Conversion error: {e}")
        return None

def apply_cell_style(cell, text, bold=False, size=11, alignment=0):
    """Clean cell and apply text with styling (alignment: 0=Left, 1=Center)"""
    from docx.shared import Pt
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    cell.text = ""
    paragraph = cell.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER if alignment == 1 else WD_ALIGN_PARAGRAPH.LEFT
    run = paragraph.add_run(str(text))
    run.bold = bold
    run.font.size = Pt(size)
    paragraph.paragraph_format.space_before = Pt(1)
    paragraph.paragraph_format.space_after = Pt(1)

def create_distribution_charts(co_marks, bl_marks):
    """Generate PNG charts: CO as Bar, BL as Pie"""
    try:
        import matplotlib.pyplot as plt
        plt.switch_backend('Agg')
    except ImportError:
        return None, None
    
    # Filter out zero values
    co_data = {k: v for k, v in co_marks.items() if v > 0}
    bl_data = {k: v for k, v in bl_marks.items() if v > 0}
    
    if not co_data and not bl_data:
        return None, None
        
    # 1. CO Bar Chart (Swapped)
    co_buf = io.BytesIO()
    if co_data:
        fig1, ax1 = plt.subplots(figsize=(6, 4))
        ax1.bar(co_data.keys(), co_data.values(), color='#4e79a7')
        ax1.set_title("Course Outcome Mark Distribution")
        ax1.set_ylabel('Total Marks')
        ax1.set_xlabel('Outcomes')
        plt.savefig(co_buf, format='png', bbox_inches='tight', dpi=100)
        plt.close(fig1)
        co_buf.seek(0)
    
    # 2. BL Pie Chart (Swapped)
    bl_buf = io.BytesIO()
    if bl_data:
        fig2, ax2 = plt.subplots(figsize=(5, 5))
        ax2.pie(bl_data.values(), labels=bl_data.keys(), autopct='%1.1f%%', startangle=90, colors=plt.cm.Pastel1.colors)
        ax2.set_title("Bloom's Taxonomy Level Distribution", pad=20)
        plt.savefig(bl_buf, format='png', bbox_inches='tight', dpi=100)
        plt.close(fig2)
        bl_buf.seek(0)
        
    return co_buf, bl_buf

def generate_word_qp(template_path, mcq_questions, six_questions, twelve_questions, meta):
    # If requested path is .doc, we must convert first or find .docx
    if template_path.endswith('.doc') and os.path.exists(template_path):
        new_path = convert_doc_to_docx(template_path)
        if new_path:
            template_path = new_path
        else:
            # Fallback to .docx if same name exists
            docx_path = template_path + 'x'
            if os.path.exists(docx_path):
                template_path = docx_path
            else:
                raise ValueError(f"Cannot process .doc file directly. Please provide a .docx file or ensure Microsoft Word is installed for conversion. Attempted to find: {docx_path}")

    if not os.path.exists(template_path):
        # Try to find .doc and convert if .docx is missing
        if template_path.endswith('.docx'):
            doc_alt = template_path[:-1] # .doc
            if os.path.exists(doc_alt):
                new_path = convert_doc_to_docx(doc_alt)
                if new_path:
                    template_path = new_path
                else:
                    raise FileNotFoundError(f"Template {template_path} not found and .doc conversion failed.")
            else:
                # Last ditch effort: search for any of the known names
                for alt_name in ["preuniversityformat.docx", "preuniversityformat.doc", "formatpreuniv.docx"]:
                    if os.path.exists(alt_name):
                        if alt_name.endswith('.doc'):
                            template_path = convert_doc_to_docx(alt_name) or alt_name
                        else:
                            template_path = alt_name
                        break
                else:
                    raise FileNotFoundError(f"Template not found: {template_path}")
        else:
            raise FileNotFoundError(f"Template not found: {template_path}")

    from docx import Document
    from docx.shared import Pt, Inches
    doc = Document(template_path)
    if not doc.tables:
        raise ValueError("No tables found in template")
    
    table0 = doc.tables[0] # Main Paper
    
    # helper for Table 0 question placement
    def fill_q(row_idx, q_num, question_text, marks, co, bl):
        row = table0.rows[row_idx]
        apply_cell_style(row.cells[0], q_num)
        apply_cell_style(row.cells[1], question_text)
        if len(row.cells) > 3: apply_cell_style(row.cells[3], marks)
        if len(row.cells) > 4: apply_cell_style(row.cells[4], co)
        if len(row.cells) > 5: apply_cell_style(row.cells[5], bl)

    # Fill Header (Rows 0-4)
    if meta.get('code'): 
        apply_cell_style(table0.rows[0].cells[0], f"SUB. CODE: {meta['code']}")
        if len(doc.tables) > 3: apply_cell_style(doc.tables[3].rows[0].cells[0], f"SUB. CODE: {meta['code']}")
    if meta.get('name'): 
        apply_cell_style(table0.rows[0].cells[2], f"SUB.NAME: {meta['name']}")
        if len(doc.tables) > 3: apply_cell_style(doc.tables[3].rows[0].cells[2], f"SUB.NAME: {meta['name']}")
    if meta.get('degree'): 
        apply_cell_style(table0.rows[1].cells[0], f"DEGREE: {meta['degree']}")
        if len(doc.tables) > 3: apply_cell_style(doc.tables[3].rows[1].cells[0], f"DEGREE: {meta['degree']}")
    if meta.get('branch'): 
        apply_cell_style(table0.rows[1].cells[2], f"BRANCH: {meta['branch']}")
        if len(doc.tables) > 3: apply_cell_style(doc.tables[3].rows[1].cells[2], f"BRANCH: {meta['branch']}")
    if meta.get('sem'): 
        apply_cell_style(table0.rows[2].cells[0], f"YEAR/SEMESTER: {meta['sem']}")
        if len(doc.tables) > 3: apply_cell_style(doc.tables[3].rows[2].cells[0], f"YEAR/SEMESTER: {meta['sem']}")
    if meta.get('date'): 
        apply_cell_style(table0.rows[4].cells[0], f"DATE: {meta['date']}")
        if len(doc.tables) > 3: apply_cell_style(doc.tables[3].rows[4].cells[0], f"DATE: {meta['date']}")

    # Set Section Headers in Table 0
    if len(table0.rows) > 5:
        apply_cell_style(table0.rows[5].cells[0], "")
        apply_cell_style(table0.rows[5].cells[1], "PART A - 10x1=10 Marks - Answer All Questions (MCQ)", bold=True, size=12, alignment=1)
        
    if len(table0.rows) > 17:
        apply_cell_style(table0.rows[17].cells[0], "")
        apply_cell_style(table0.rows[17].cells[1], "PART B - 5x6=30 Marks - Answer ANY FIVE Questions (Descriptive)", bold=True, size=12, alignment=1)
        
    if len(table0.rows) > 26:
        apply_cell_style(table0.rows[26].cells[0], "")
        apply_cell_style(table0.rows[26].cells[1], "PART C - 5x12=60 Marks - Answer ALL Questions (Either/Or pattern)", bold=True, size=12, alignment=1)

    # Note: Table 3 (Answer Key) headers removed to create a single flat list (Q1 to Q28).

    # Fill Part A (Q1-Q10) -> Rows 7 to 16
    for i, q in enumerate(mcq_questions[:10]):
        options = q.get('options', {})
        q_text = q.get('question', '')
        full_text = f"{q_text}\n(a) {options.get('A','')} (b) {options.get('B','')} (c) {options.get('C','')} (d) {options.get('D','')}"
        fill_q(7+i, i+1, full_text, "1", q.get('co',''), q.get('bl',''))
        # Fill table 3 (Answer Key) if available
        if len(doc.tables) > 3:
            row_a = doc.tables[3].rows[6+i]
            apply_cell_style(row_a.cells[0], str(i+1), bold=True)
            # Use AI generated answer if available
            ans_key = q.get('answer', 'A').strip().upper()
            if len(ans_key) > 5: # If AI already gave full text
                q_ans = ans_key
            else:
                # Reconstruct full answer text for the key
                options_raw = q.get('options', {})
                if isinstance(options_raw, dict):
                    ans_text = options_raw.get(ans_key, "Correct Answer")
                else:
                    ans_text = str(options_raw) if options_raw else "Correct Answer"
                q_ans = f"{ans_key}) {ans_text}"
            
            apply_cell_style(row_a.cells[1], q_ans)
            if len(row_a.cells) > 3: apply_cell_style(row_a.cells[3], "1")

    # Fill Part B (Q11-Q18) -> Rows 18 to 25
    for i, q in enumerate(six_questions[:8]):
        fill_q(18+i, i+11, q.get('question', ''), "6", q.get('co',''), q.get('bl',''))
        # Fill table 3 (Answer Key) if available
        if len(doc.tables) > 3:
            row_a = doc.tables[3].rows[16+i]
            apply_cell_style(row_a.cells[0], str(i+11), bold=True)
            
            # Use AI generated answer list if available
            ans_content = q.get('answer', [])
            if isinstance(ans_content, list):
                ans_text = "\n".join(ans_content)
            else:
                ans_text = str(ans_content)
                
            apply_cell_style(row_a.cells[1], ans_text)
            if len(row_a.cells) > 3: apply_cell_style(row_a.cells[3], "6")

    # Fill Part C (Q19-Q28) -> Rows 27 to 41 (skipping OR rows)
    q_idx = 0
    row_idx = 27
    while q_idx < len(twelve_questions) and row_idx < 42:
        q = twelve_questions[q_idx]
        fill_q(row_idx, 19+q_idx, q.get('question', ''), "12", q.get('co',''), q.get('bl',''))
        
        # Fill table 3 (Answer Key) if available
        if len(doc.tables) > 3:
            if 24+q_idx < len(doc.tables[3].rows):
                row_a = doc.tables[3].rows[24+q_idx]
                apply_cell_style(row_a.cells[0], str(19+q_idx), bold=True)
                
                # Use AI generated answer list if available
                ans_content = q.get('answer', [])
                if isinstance(ans_content, list):
                    ans_text = "\n".join(ans_content)
                else:
                    ans_text = str(ans_content)
                    
                apply_cell_style(row_a.cells[1], ans_text)
                if len(row_a.cells) > 3: apply_cell_style(row_a.cells[3], "12")

        q_idx += 1
        row_idx += 1
        if row_idx < 42 and "[OR]" in table0.rows[row_idx].cells[1].text.upper():
            row_idx += 1 # skip OR row

    # Fill Table 1 (Mark Distribution)
    co_marks = {f"CO{i}": 0 for i in range(1, 7)}
    bl_marks = {f"L{i}": 0 for i in range(1, 7)}
    
    for q in mcq_questions[:10]:
        co_marks[q.get('co', 'CO1')] += 1
        bl_marks[q.get('bl', 'L2')] += 1
    for q in six_questions[:8]:
        co_marks[q.get('co', 'CO1')] += 6
        bl_marks[q.get('bl', 'L2')] += 6
    for q in twelve_questions[:10]:
        co_marks[q.get('co', 'CO1')] += 12
        bl_marks[q.get('bl', 'L2')] += 12

    if len(doc.tables) > 1:
        table1 = doc.tables[1]
        # Population of stats table
        for i in range(1, 7):
            key = f"CO{i}"
            if i < len(table1.rows[2].cells):
                apply_cell_style(table1.rows[2].cells[i], str(co_marks[key]) if co_marks[key] > 0 else "")
        for i in range(1, 7):
            key = f"L{i}"
            col_idx = i + 6
            if col_idx < len(table1.rows[2].cells):
                apply_cell_style(table1.rows[2].cells[col_idx], str(bl_marks[key]) if bl_marks[key] > 0 else "")

    # Fill Table 2 (Course Outcomes)
    if len(doc.tables) > 2:
        table2 = doc.tables[2]
        co_data = getattr(st.session_state, 'course_outcomes', {})
        for i, (co_code, co_info) in enumerate(list(co_data.items())[:6]):
            if i < len(table2.rows):
                apply_cell_style(table2.rows[i].cells[0], co_code)
                apply_cell_style(table2.rows[i].cells[1], co_info.get('description', ''))

    # Add Charts and Summary Tables at the end
    try:
        co_img, bl_img = create_distribution_charts(co_marks, bl_marks)
        if co_img or bl_img:
            doc.add_heading('Assessment Analysis', level=1)
            
            # Add summary tables as requested
            doc.add_heading("Bloom's Taxonomy Level Distribution", level=2)
            bl_table = doc.add_table(rows=2, cols=6)
            bl_table.style = 'Table Grid'
            for i, level in enumerate(['L1', 'L2', 'L3', 'L4', 'L5', 'L6']):
                bl_table.cell(0, i).text = level
                bl_table.cell(1, i).text = str(bl_marks.get(level, 0))
            
            doc.add_heading("Course Outcome Mark Distribution", level=2)
            co_table = doc.add_table(rows=2, cols=6)
            co_table.style = 'Table Grid'
            for i, co in enumerate(['CO1', 'CO2', 'CO3', 'CO4', 'CO5', 'CO6']):
                co_table.cell(0, i).text = co
                co_table.cell(1, i).text = str(co_marks.get(co, 0))
            
            if bl_img:
                doc.add_heading("Bloom's Level Distribution (Pie Chart)", level=2)
                doc.add_picture(bl_img, width=Inches(4.5))
            
            if co_img:
                doc.add_heading("Course Outcome Distribution (Bar Chart)", level=2)
                doc.add_picture(co_img, width=Inches(5))
    except Exception as chart_err:
        print(f"Chart error: {chart_err}")

    # Save to bytes
    bio = io.BytesIO()
    doc.save(bio)
    bio.seek(0)
    return bio




def main():
    st.title("Question Paper Generator")
    st.markdown("### Generate complete question papers from any syllabus")

    # Ensure sidebar opens automatically when the app first loads.
    components.html(
        """
        <script>
        (function () {
            const openSidebarIfNeeded = () => {
                const expandBtn = window.parent.document.querySelector('button[data-testid="stExpandSidebarButton"]');
                if (expandBtn && expandBtn.offsetParent !== null) {
                    expandBtn.click();
                }
            };

            setTimeout(openSidebarIfNeeded, 50);
        })();
        </script>
        """,
        height=0,
        width=0,
    )

    st.markdown(
        """
        <div class="bottom-credit-card">
            Implemented by: Vijay Srinivasan R<br>
            Facilitated by: Arun M, ChinchuNair
        </div>
        """,
        unsafe_allow_html=True
    )
    
    # Sidebar
    with st.sidebar:
        st.header("Configuration")

        st.subheader("API Configuration")
        st.text_input(
            "Enter GROQ API Key",
            type="password",
            key="groq_api_key_input",
            help="Required for question generation"
        )
        st.markdown("---")
        
        # File upload
        st.subheader("Upload Syllabus")
        uploaded_file = st.file_uploader(
            "Choose a file",
            type=['txt', 'pdf', 'docx'],
            help="Upload syllabus in TXT, PDF, or DOCX format"
        )
        
        st.markdown("---")
        st.markdown("### Question Distribution")
        st.markdown("""
        **One Mark (MCQ)**: 10 questions  
        **Six Mark**: 8 questions  
        **Twelve Mark**: 10 questions
        
        *Set difficulty for each unit after analyzing the syllabus.*
        """)
    
    # Main area
    if uploaded_file is not None:
        # Reset analysis if a new file is uploaded
        if 'last_uploaded_file' not in st.session_state or st.session_state.last_uploaded_file != uploaded_file.name:
            st.session_state.last_uploaded_file = uploaded_file.name
            # Clear previous results
            keys_to_clear = ['units', 'course_outcomes', 'syllabus_analyzed', 'syllabus_text', 
                           'paper_generated', 'mcq_questions', 'six_questions', 'twelve_questions',
                           'generated_difficulty', 'generated_timestamp', 'last_syllabus_filename']
            for key in keys_to_clear:
                if key in st.session_state:
                    del st.session_state[key]
            # No return here, proceed to show the file and analyze button

        col1, col2 = st.columns([2, 1])
        
        with col1:
            st.success(f"File uploaded: {uploaded_file.name}")
        
        with col2:
            analyze_button = st.button("Analyze Syllabus", use_container_width=True)
            if analyze_button:
                # Clear previous paper when re-analyzing
                keys_to_clear = ['paper_generated', 'mcq_questions', 'six_questions', 'twelve_questions']
                for key in keys_to_clear:
                    if key in st.session_state:
                        del st.session_state[key]
        
        if analyze_button or 'syllabus_analyzed' in st.session_state:
            if 'units' not in st.session_state:
                with st.spinner("Analyzing syllabus..."):
                    syllabus_text = extract_text_from_file(uploaded_file)
                    
                    if syllabus_text:
                        st.session_state.syllabus_text = syllabus_text # Store for meta extraction
                        units = analyze_syllabus(syllabus_text)
                        
                        if units:
                            # Store both units and course outcomes in session state
                            if isinstance(units, dict) and 'units' in units:
                                # If analyze_syllabus returned a structured response with units and course_outcomes
                                st.session_state.units = units['units']
                                st.session_state.course_outcomes = units.get('course_outcomes', {})
                            else:
                                # If analyze_syllabus returned just the units dict
                                st.session_state.units = units
                                st.session_state.course_outcomes = getattr(st.session_state, 'course_outcomes', {})
                            st.session_state.syllabus_analyzed = True
                        else:
                            st.error("Failed to analyze syllabus. Please try again.")
                            return
            
            if 'units' in st.session_state:
                st.markdown("### Extracted Syllabus Content")
                
                tab1, tab2 = st.tabs(["Units", "Course Outcomes"])
                
                with tab1:
                    # Check if units is a list or dict
                    if isinstance(st.session_state.units, dict):
                        for unit_name, unit_content in st.session_state.units.items():
                            with st.expander(f"**{unit_name}**", expanded=False):
                                st.write(unit_content)
                    elif isinstance(st.session_state.units, list):
                        for i, unit_content in enumerate(st.session_state.units):
                            unit_name = f"Unit {i+1}"
                            with st.expander(f"**{unit_name}**", expanded=False):
                                st.write(unit_content)
                
                with tab2:
                    if st.session_state.get('course_outcomes'):
                        for co_code, co_details in st.session_state.course_outcomes.items():
                            st.markdown(f"**{co_code}**: {co_details['description']} ({co_details['level']})")
                    else:
                        st.info("No explicit Course Outcomes found in syllabus. Using defaults.")
                
                st.markdown("---")
                
                # Unit-wise Difficulty Selection
                st.subheader("Difficulty by Unit")
                unit_diff_selections = {}
                
                # Default seed for dropdowns
                default_diff = "Medium" 
                
                # Check directly if units is a list or dict
                # We use columns to display them compactly
                if isinstance(st.session_state.units, dict):
                    cols = st.columns(2)
                    for i, unit_name in enumerate(st.session_state.units.keys()):
                        with cols[i % 2]:
                            unit_diff_selections[unit_name] = st.selectbox(
                                f"Difficulty for {unit_name}",
                                ["Easy", "Medium", "Hard"],
                                key=f"diff_{unit_name}",
                                index=1 # Default to Medium
                            ).lower()
                elif isinstance(st.session_state.units, list):
                    cols = st.columns(2)
                    for i in range(len(st.session_state.units)):
                        unit_name = f"Unit {i+1}"
                        with cols[i % 2]:
                            unit_diff_selections[unit_name] = st.selectbox(
                                f"Difficulty for {unit_name}",
                                ["Easy", "Medium", "Hard"],
                                key=f"diff_{unit_name}",
                                index=1 # Default to Medium
                            ).lower()

                api_key = st.session_state.get("groq_api_key_input", "").strip()
                key_missing = not api_key
                if key_missing:
                    st.error("Please enter GROQ API key in the sidebar to generate the question paper.")

                # Generate button
                if st.button("Generate Question Paper", use_container_width=True, type="primary", disabled=key_missing):
                    os.environ["GROQ_API_KEY"] = api_key
                    generate_question_paper(st.session_state.units, unit_diff_selections, uploaded_file.name)
                
                # If paper was already generated, display it
                if st.session_state.get('paper_generated'):
                    display_generated_paper()

def display_generated_paper():
    """Display the already generated question paper stored in session state"""
    if 'mcq_questions' not in st.session_state:
        return

    mcq_questions = st.session_state.mcq_questions
    six_questions = st.session_state.six_questions
    twelve_questions = st.session_state.twelve_questions
    difficulty_display = st.session_state.generated_difficulty
    timestamp = st.session_state.generated_timestamp
    syllabus_filename = st.session_state.get('last_syllabus_filename', "Question_Paper")
    
    st.markdown("---")
    st.markdown("# COMPLETE QUESTION PAPER")
    st.markdown(f"**Difficulty**: {difficulty_display} | **Generated**: {timestamp}")
    
    # Section A: MCQs
    syllabus_base = os.path.splitext(syllabus_filename)[0] if syllabus_filename else "Question_Paper"
    
    # Store the syllabus base name in session state for other functions if needed
    st.session_state.syllabus_base = syllabus_base

    # Generate PDF and download button
    pdf_buffer = generate_pdf(mcq_questions, six_questions, twelve_questions, difficulty_display)
    st.download_button(
        label="Download Question Paper as PDF",
        data=pdf_buffer,
        file_name=f"{syllabus_base}.pdf",
        mime="application/pdf",
        use_container_width=True,
        key="pdf_download_persistent"
    )
    
    # Generate Word Document using template
    try:
        # Default meta info
        meta = {
            "code": "EBCS2201",
            "name": "Subject Name",
            "degree": "B.Tech",
            "branch": "CSE",
            "sem": "III/VI",
            "date": datetime.now().strftime('%d-%m-%Y')
        }
        
        if 'syllabus_text' in st.session_state:
            text = st.session_state.syllabus_text
            code_match = re.search(r'([A-Z]{2,}\d{4,})', text)
            if code_match: meta['code'] = code_match.group(1)
            name_match = re.search(r'(?i)Course Title\s*:\s*(.*)', text)
            if name_match: meta['name'] = name_match.group(1).strip()
        
        formatted_doc = generate_word_qp("preuniversityformat.docx", mcq_questions, six_questions, twelve_questions, meta)
        st.success(f"Professional Word document created: {syllabus_base}.docx")
        st.download_button(
            label="Download Question Paper as Word (.docx)",
            data=formatted_doc,
            file_name=f"{syllabus_base}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            use_container_width=True,
            key="word_download_persistent"
        )
    except Exception as e:
        st.warning(f"Note: Word document generation requires template 'preuniversityformat.docx'. Error: {e}")

    st.markdown("---")
    
    # Section A - Display all questions
    st.markdown('<div class="section-header">PART A: 10x1=10 Marks - Answer All Questions (MCQ)</div>', unsafe_allow_html=True)
    st.markdown("")
    
    for idx, q in enumerate(mcq_questions, 1):
        st.markdown(f'<div class="question-box">', unsafe_allow_html=True)
        st.markdown(f"**Q{idx}.** {q.get('question', 'Question text missing')}")
        options = q.get('options', {})
        if isinstance(options, str): options = {"A": "A", "B": "B", "C": "C", "D": "D"}
        st.markdown(f"&nbsp;&nbsp;&nbsp;&nbsp;**A)** {options.get('A', 'Option A')}")
        st.markdown(f"&nbsp;&nbsp;&nbsp;&nbsp;**B)** {options.get('B', 'Option B')}")
        st.markdown(f"&nbsp;&nbsp;&nbsp;&nbsp;**C)** {options.get('C', 'Option C')}")
        st.markdown(f"&nbsp;&nbsp;&nbsp;&nbsp;**D)** {options.get('D', 'Option D')}")
        st.markdown('</div>', unsafe_allow_html=True)
    
    # Section B - Display all questions
    st.markdown('<div class="section-header">PART B: 5x6=30 Marks - Answer ANY FIVE Questions (Descriptive)</div>', unsafe_allow_html=True)
    st.markdown("")
    
    for idx, q in enumerate(six_questions, 11):
        st.markdown(f'<div class="question-box">', unsafe_allow_html=True)
        st.markdown(f"**Q{idx}.** {q.get('question', 'Question text missing')} **(6 marks)**")
        st.markdown('</div>', unsafe_allow_html=True)
    
    # Section C - Display all questions
    st.markdown('<div class="section-header">PART C: 5x12=60 Marks - Answer ALL Questions (Descriptive)</div>', unsafe_allow_html=True)
    st.markdown("")
    
    for idx, q in enumerate(twelve_questions, 19):
        st.markdown(f'<div class="question-box">', unsafe_allow_html=True)
        st.markdown(f"**Q{idx}.** {q.get('question', 'Question text missing')} **(12 marks)**")
        st.markdown('</div>', unsafe_allow_html=True)
    
    st.markdown("---")
    st.markdown("### Assessment Analysis")
    
    # Calculate distributions
    co_marks = {f"CO{i}": 0 for i in range(1, 7)}
    bl_marks = {f"L{i}": 0 for i in range(1, 7)}
    
    for q in mcq_questions:
        co_marks[q.get('co', 'CO1')] += 1
        bl_marks[q.get('bl', 'L2')] += 1
    for q in six_questions:
        co_marks[q.get('co', 'CO1')] += 6
        bl_marks[q.get('bl', 'L2')] += 6
    for q in twelve_questions:
        co_marks[q.get('co', 'CO1')] += 12
        bl_marks[q.get('bl', 'L2')] += 12
        
    co_summary = {k: v for k, v in co_marks.items() if v > 0}
    bl_summary = {k: v for k, v in bl_marks.items() if v > 0}
    
    st.markdown("#### Mark Distribution Tables")
    colA, colB = st.columns(2)
    with colA:
        st.markdown("**Course Outcome Distribution**")
        st.table(co_summary)
    with colB:
        st.markdown("**Bloom's Taxonomy Level Distribution**")
        st.table(bl_summary)
        
    co_chart, bl_chart = create_distribution_charts(co_marks, bl_marks)
    if co_chart and bl_chart:
        colX, colY = st.columns(2)
        with colX:
            st.image(co_chart, caption="Course Outcome Distribution (Bar Chart)")
        with colY:
            st.image(bl_chart, caption="Bloom's Level Distribution (Pie Chart)")
    
    st.markdown("---")
    st.markdown("### Summary Statistics")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("MCQs Generated", "10", "1 mark each")
    with col2:
        st.metric("Six Mark Questions", "8", "6 marks each")
    with col3:
        st.metric("Twelve Mark Questions", "10", "12 marks each")
    
    st.info(f"All questions saved to history files.")

def generate_question_paper(units, difficulty, syllabus_filename="Question_Paper"):
    """Generate complete question paper and store in session state"""
    
    st.markdown("## Generating Question Paper...")

    api_key = st.session_state.get("groq_api_key_input", "").strip()
    if not api_key:
        st.error("Please enter GROQ API key in the sidebar before generating.")
        return
    os.environ["GROQ_API_KEY"] = api_key
    
    # Distributions are now handled internally per unit based on difficulty
    mcq_dist = []
    six_dist = []
    twelve_dist = []
    
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # Section A: MCQs
    st.markdown("### Section A: Generating MCQs (1 mark each)...")
    progress_mcq = st.progress(0)
    
    # Import inside function for speed
    from one_marks import generate_mcq_questions
    
    course_outcomes = getattr(st.session_state, 'course_outcomes', None)
    mcq_questions = generate_mcq_questions(units, difficulty, 10, None, course_outcomes, progress_mcq)
    
    # Ensure all questions have an answer key for the document
    for q in mcq_questions:
        if 'answer' not in q:
            ans_key = random.choice(['A', 'B', 'C', 'D'])
            options = q.get('options', {})
            if isinstance(options, dict):
                q['answer'] = f"{ans_key}) {options.get(ans_key, 'Correct mapping')}"
            else:
                q['answer'] = ans_key
    
    # Save MCQ history
    mcq_history = load_question_history(ONE_MARKS_HISTORY)
    # Handle both dict and list formats for units
    if isinstance(units, dict):
        unit_names = list(units.keys())
    elif isinstance(units, list):
        unit_names = [f"Unit {i+1}" for i in range(len(units))]
    else:
        unit_names = []
    for idx, q in enumerate(mcq_questions):
        # Determine unit based on format
        if isinstance(units, dict):
            unit_idx = idx // 2 # Approximation for history, though logic is more complex in generation
            mcq_unit = unit_names[unit_idx] if unit_idx < len(unit_names) else unit_names[-1] if unit_names else "Unknown Unit"
        elif isinstance(units, list):
            unit_idx = idx // 2
            mcq_unit = unit_names[unit_idx] if unit_idx < len(unit_names) else unit_names[-1] if unit_names else "Unknown Unit"
        else:
            mcq_unit = "Unknown Unit"
            
        # Determine actual difficulty for this unit
        unit_diff = "medium"
        if isinstance(difficulty, dict):
            unit_diff = difficulty.get(mcq_unit, "medium")
        elif isinstance(difficulty, str):
            unit_diff = difficulty
        
        mcq_history["questions"].append({
            "question": q.get('question', ''),
            "options": q.get('options', {}),
            "type": q.get('type', 'concept'),
            "co": q.get('co', 'CO1'),
            "bl": q.get('bl', 'L2'),
            "unit": mcq_unit,
            "difficulty": unit_diff,
            "generated_at": timestamp
        })
    mcq_history["count"] = len(mcq_history["questions"])
    save_question_history(ONE_MARKS_HISTORY, mcq_history)
    
    # Section B: Six marks
    st.markdown("### Section B: Generating 6-mark questions...")
    progress_six = st.progress(0)
    
    # Import inside function for speed
    from six_marks import generate_six_mark_questions
    
    six_questions = generate_six_mark_questions(units, difficulty, 8, six_dist, course_outcomes, progress_six)
    
    if len(six_questions) != 8:
        st.error(f"Failed to generate 8 six-mark questions. Got {len(six_questions)} questions.")
        return
    
    # Ensure all questions have an answer key
    for q in six_questions:
        if 'answer' not in q:
            q['answer'] = [
                "1. Core concept definition and technical overview.",
                "2. System architecture and main components.",
                "3. Operational mechanism or process workflow.",
                "4. Practical case study or numerical application.",
                "5. Advantages, disadvantages, and performance tradeoffs.",
                "6. Summary of significance in the given context."
            ]
    
    # Save six marks history
    six_history = load_question_history(SIX_MARKS_HISTORY)
    for idx, q in enumerate(six_questions):
        # Determine unit based on format
        if isinstance(units, dict):
            six_unit = unit_names[min(idx // 2, len(unit_names) - 1)] if unit_names else "Unknown Unit"
        elif isinstance(units, list):
            six_unit = unit_names[min(idx // 2, len(unit_names) - 1)] if unit_names else "Unknown Unit"
        else:
            six_unit = "Unknown Unit"

        # Determine actual difficulty for this unit
        unit_diff = "medium"
        if isinstance(difficulty, dict):
            unit_diff = difficulty.get(six_unit, "medium")
        elif isinstance(difficulty, str):
            unit_diff = difficulty
        
        six_history["questions"].append({
            "question": q.get('question', ''),
            "marks": q.get('marks', 6),
            "type": q.get('type', 'concept'),
            "co": q.get('co', 'CO1'),
            "bl": q.get('bl', 'L2'),
            "unit": six_unit,
            "difficulty": unit_diff,
            "generated_at": timestamp,
            "question_number": idx + 11
        })
    six_history["count"] = len(six_history["questions"])
    save_question_history(SIX_MARKS_HISTORY, six_history)
    
    # Section C: Twelve marks
    st.markdown("### Section C: Generating 12-mark questions...")
    progress_twelve = st.progress(0)
    
    # Import inside function for speed
    from twelve_marks import generate_twelve_mark_questions
    
    twelve_questions = generate_twelve_mark_questions(units, difficulty, 10, twelve_dist, course_outcomes, progress_twelve)
    
    if len(twelve_questions) != 10:
        st.error(f"Failed to generate 10 twelve-mark questions. Got {len(twelve_questions)} questions.")
        return

    # Ensure all questions have an answer key
    for q in twelve_questions:
        if 'answer' not in q:
            q['answer'] = [
                "1. Comprehensive introduction and historical background.",
                "2. Detailed system model or architectural framework.",
                "3. In-depth technical process and algorithmic steps.",
                "4. Mathematical foundations or quantitative specifications.",
                "5. Scalability, security, and deployment considerations.",
                "6. Critical comparative analysis with alternative solutions.",
                "7. Edge cases, limitations, and potential optimizations.",
                "8. Impact of real-world constraints on performance.",
                "9. Future trends and potential research directions.",
                "10. Final synthesis and implementation checklist."
            ]
    
    # Save twelve marks history
    twelve_history = load_question_history(TWELVE_MARKS_HISTORY)
    for idx, q in enumerate(twelve_questions):
        # Determine unit based on format
        if isinstance(units, dict):
            unit_idx = idx // 2
            twelve_unit = unit_names[unit_idx] if unit_idx < len(unit_names) else unit_names[-1] if unit_names else "Unknown Unit"
        elif isinstance(units, list):
            unit_idx = idx // 2
            twelve_unit = unit_names[unit_idx] if unit_idx < len(unit_names) else unit_names[-1] if unit_names else "Unknown Unit"
        else:
            twelve_unit = "Unknown Unit"
            
        # Determine actual difficulty for this unit
        unit_diff = "medium"
        if isinstance(difficulty, dict):
            unit_diff = difficulty.get(twelve_unit, "medium")
        elif isinstance(difficulty, str):
            unit_diff = difficulty
        
        twelve_history["questions"].append({
            "question": q.get('question', ''),
            "marks": q.get('marks', 12),
            "type": q.get('type', 'concept'),
            "co": q.get('co', 'CO1'),
            "bl": q.get('bl', 'L2'),
            "unit": twelve_unit,
            "difficulty": difficulty,
            "generated_at": timestamp,
            "question_number": idx + 19
        })
    twelve_history["count"] = len(twelve_history["questions"])
    save_question_history(TWELVE_MARKS_HISTORY, twelve_history)
    
    # Derive a display string for difficulty
    difficulty_display = "Mixed/Custom"
    if isinstance(difficulty, str):
        difficulty_display = difficulty
    elif isinstance(difficulty, dict):
        difficulty_display = "Unit-wise Custom"

    # Store results in session state for persistence
    st.session_state.mcq_questions = mcq_questions
    st.session_state.six_questions = six_questions
    st.session_state.twelve_questions = twelve_questions
    st.session_state.generated_difficulty = difficulty_display
    st.session_state.generated_timestamp = timestamp
    st.session_state.last_syllabus_filename = syllabus_filename
    st.session_state.paper_generated = True
    
    # Trigger a rerun to show the generated paper properly
    st.rerun()

if __name__ == "__main__":
    main()
