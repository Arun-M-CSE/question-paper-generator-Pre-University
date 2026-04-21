# Academic Question Paper Generator

## Product Overview

The Academic Question Paper Generator is an AI-powered tool that automates the creation of comprehensive examination papers from course syllabi. The system leverages advanced language models to generate diverse, curriculum-aligned questions across multiple formats and difficulty levels.

## Key Features

### 1. Multi-Format Question Generation
- **1-Mark MCQs**: Quick comprehension questions (10 questions)
- **6-Mark Questions**: Detailed analytical questions (8 questions)  
- **12-Mark Questions**: Comprehensive application questions (10 questions)

### 2. Intelligent Syllabus Processing
- Automatic extraction of course units and topics
- Support for various syllabus formats (structured, JSON-like, plain text)
- Preserves all original content without omissions

### 3. Adaptive Difficulty Levels
- **Easy**: Focus on foundational concepts
- **Medium**: Balanced mix of concepts and applications
- **Hard**: Advanced analytical and application-based questions

### 4. Smart Document Formatting
- Automatic conversion to professional Word documents
- Compact layout optimizing space utilization
- Proper question numbering and organization

## Technical Architecture

### Core Technologies
- **Frontend**: Streamlit web application
- **AI Engine**: Groq API with Llama 3.1-8b-instant model
- **Document Processing**: python-docx, reportlab
- **File Handling**: PyPDF2, python-docx

### Supported Formats
- **Input**: TXT, PDF, DOCX syllabus files
- **Output**: PDF question papers, formatted Word documents
- **Compatibility**: Cross-platform support

## Supported Subjects

The system is designed to work with any academic subject:
- **Computer Science**: Machine Learning, Compiler Design, Data Structures, etc.
- **Engineering**: Various engineering disciplines
- **Sciences**: Mathematics, Physics, Chemistry, etc.
- **Management**: Business, Economics, etc.

## System Requirements

### Software Dependencies
- Python 3.8+
- Groq API key (for AI processing)
- All dependencies listed in `requirements.txt`

### Hardware Requirements
- Minimum 4GB RAM
- Internet connection (for API calls)
- 100MB available disk space

## Installation & Setup

1. Clone the repository
2. Install dependencies: `pip install -r requirements.txt`
3. Configure `.env` with your Groq API key
4. Run: `streamlit run main.py`

## Usage Workflow

1. Upload course syllabus (TXT/PDF/DOCX)
2. Select difficulty level
3. System analyzes and extracts units
4. Generate complete question paper
5. Download in desired format (PDF or Word)

## Quality Assurance

### Question Diversity
- Multiple question types (conceptual, scenario-based, application)
- Varied question starters to avoid repetition
- Curriculum-alignment verification

### Content Completeness
- All syllabus topics preserved
- Comprehensive coverage across units
- No topic omissions during extraction

## Integration Points

### API Services
- Groq cloud API for AI processing
- Secure API key management via environment variables

### Document Templates
- Customizable Word templates (mtech.docx)
- Professional formatting standards
- Brand-compliant layouts

## Maintenance & Updates

### Auto-Generated Files
- Question history logs (safe to delete)
- Cache files (__pycache__)
- Temporary processing files

### Core Files
- Application logic (main.py, qformat.py)
- Template files (mtech.docx)
- Configuration (.env, requirements.txt)

## Performance Characteristics

- **Processing Speed**: ~2-5 minutes per complete paper
- **Question Quality**: High diversity and curriculum alignment
- **Format Support**: Universal syllabus format compatibility
- **Output Quality**: Professional-grade document formatting

## Security & Privacy

- All processing occurs securely via API calls
- No local storage of sensitive syllabus content
- API keys stored in secure environment variables

## Support & Troubleshooting

Common issues and solutions are documented in the application interface. For technical support, contact the development team through standard channels.

---

**Version**: 1.0  
**Last Updated**: January 2026  
**Platform**: Cross-platform compatible  
**License**: As per project requirements