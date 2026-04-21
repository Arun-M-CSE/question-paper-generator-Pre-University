import os
import json
import random
from datetime import datetime
from groq import Groq
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Groq client initialized inside functions

def generate_twelve_mark_questions(units, difficulty, num_questions, question_types, course_outcomes=None, progress_bar=None):
    """Generate 12-mark questions based on units and difficulty"""
    all_questions = []
    all_previous_questions = load_all_question_histories()
    
    # Handle both dict and list formats for units
    if isinstance(units, dict):
        unit_names = list(units.keys())
        total_units = len(units)
        units_enum = enumerate(units.items())
    elif isinstance(units, list):
        unit_names = [f"Unit {i+1}" for i in range(len(units))]
        total_units = len(units)
        units_enum = enumerate(zip(unit_names, units))
    else:
        unit_names = []
        total_units = 0
        units_enum = enumerate([])
    
    # All units: 2 questions each
    unit_question_count = {unit: 2 for unit in unit_names[:5]}
    
    # helper for distribution
    def get_types(diff, count):
        diff = diff.lower()
        if diff == "easy":
            pool = ['concept'] * 5 + ['scenario'] * 3 + ['application'] * 2
        elif diff == "medium":
            pool = ['concept'] * 4 + ['scenario'] * 4 + ['application'] * 2
        else: # hard
            pool = ['concept'] * 4 + ['scenario'] * 5 + ['application'] * 1
        # If pool is smaller than count, handle it
        if len(pool) < count:
            return [random.choice(pool) for _ in range(count)]
        return random.sample(pool, count)

    question_idx = 0
    
    for idx, (unit_name, unit_content) in units_enum:
        if unit_name not in unit_question_count:
            continue
            
        num_q = unit_question_count[unit_name]
        
        # Determine difficulty for this unit
        current_difficulty = "medium"
        if isinstance(difficulty, dict):
            current_difficulty = difficulty.get(unit_name, "medium")
        elif isinstance(difficulty, str):
            current_difficulty = difficulty
            
        # Determine types for this unit based on ITS difficulty
        unit_types = get_types(current_difficulty, num_q)
        
        # question_idx += num_q
        
        if progress_bar:
            progress_bar.progress((idx + 1) / len(units), f"Generating 12-mark questions from {unit_name}...")
        
        # Generate questions for this unit
        questions = generate_questions_for_unit(unit_name, unit_content, current_difficulty, 
                                             num_q, unit_types, all_previous_questions, course_outcomes)
        
        if questions and len(questions) == num_q:
            all_questions.extend(questions)
        else:
            print(f"Failed to generate {num_q} questions from {unit_name}")
            return []
    
    return all_questions

def generate_questions_for_unit(unit_name, unit_content, difficulty, num_questions, question_types, all_previous_questions, course_outcomes=None, max_retries=5):
    """Generate questions for a specific unit"""
    
    co_context = ""
    if course_outcomes:
        co_context = "\nUse these Course Outcomes (COs) and target Bloom's Levels (BLs) if applicable:\n"
        for co_code, co_details in course_outcomes.items():
            co_context += f"- {co_code}: {co_details.get('description', '')} (Target: {co_details.get('level', 'L2')})\n"

    # Determine starter words based on marks (this is for 12-mark questions)
    starters = ("Analyze", "Compare", "Examine", "Differentiate", "Test", "Investigate", "Categorize", "Infer", "Distinguish", "Diagnose", "Evaluate", "Justify", "Critique", "Validate", "Assess", "Recommend", "Defend", "Optimize", "Prioritize", "Verify", "Design", "Develop", "Construct", "Formulate", "Propose", "Create", "Build", "Model", "Invent", "Plan", "Integrate", "Solve", "Compare and evaluate", "Synthesize", "Review", "Architect", "Compare", "Differentiate between", "Elaborate", "Discuss the significance of", "Provide a detailed analysis of", "Assess the impact of", "Develop a framework for", "Critically analyze", "Formulate a solution for")
    
    prompt_parts = [
        f"Generate exactly {num_questions} unique 12-mark questions from:",
        f"{unit_name}: {unit_content}",
        co_context,
        "Requirements:",
        f"- Difficulty: {difficulty}",
        f"- These are 12-mark questions requiring comprehensive answers",
        f"- Questions MUST be short and crisp (MAX 2 lines/sentences)",
        f"- MANDATORY DIVERSITY: NEVER start two questions with the same word.",
        f"- Use varied starters from this list: {', '.join(starters)}",
        "- Avoid repetition with previous questions",
        "- For mathematical topics: Include detailed derivations, proofs, complex problem-solving",
        "- For theoretical topics: Include comprehensive explanations, algorithm design, detailed comparisons",
        "- BLOOM'S LEVEL KEYWORDS:",
        "  * L4 (Analyze): Analyze, Compare, Examine, Differentiate, Test, Investigate, Categorize, Infer, Distinguish, Diagnose",
        "  * L5 (Evaluate): Evaluate, Justify, Critique, Validate, Assess, Recommend, Defend, Optimize, Prioritize, Verify",
        "  * L6 (Create): Design, Develop, Construct, Formulate, Propose, Create, Build, Model, Invent, Plan, Integrate",
        "- BLOOM'S LEVEL CONSTRAINT:",
        "  * Use ONLY L4, L5, or L6 for 12-mark questions.",
        "  * L4: For complex analysis and multi-step derivations.",
        "  * L5: For evaluation of systems and performance optimization.",
        "  * L6: For designing new systems or proposing architectures.",
        "- CRITICAL THEORY RULE: Never ask to derive a RegEx from a general CFG (theoretically impossible). Only Regular Grammars can be converted to RegEx.",
        "- Assign the most appropriate CO and BL based on the action verb used.",
        "- CRITICAL: DO NOT mention \"According to CO...\" or any Course Outcome labels (like CO1, CO2) WITHIN the question text itself. Keep questions focused purely on the subject matter.",
        f"- SESSION DIVERSITY: Avoid starting any question with words already used in this paper: {', '.join(sorted(set([q.split()[0].rstrip(':').rstrip('?') for q in all_previous_questions if q.split()]))) or 'None'}",
        "- TOPIC CONSTRAINT: Do not repeat the same topic or concept across multiple questions.",
        "- UNIQUE VERBS: Use at least one unique technical verb from this list per question: Summarize, Differentiate, Categorize, Elaborate, Illustrate, Formulate, Critique.",
        f"- Ensure EACH of the {num_questions} questions starts with a unique word.",
        "",
        "Return ONLY valid JSON (no markdown, no extra text):",
        "[",
        "    {",
        '        "question": "Unique question text?",',
        '        "marks": 12,',
        '        "answer": [',
        '            "1. Points..."',
        '        ],',
        '        "type": "concept/scenario/application",',
        '        "co": "CO1",',
        '        "bl": "L4"',
        "    }",
        "]"
    ]
    prompt = "\n".join(prompt_parts)
    
    for attempt in range(max_retries):
        try:
            from groq import Groq
            client = Groq(api_key=os.getenv("GROQ_API_KEY"))
            
            # Add delay to avoid rate limits
            import time
            time.sleep(2)
            
            try:
                response = client.chat.completions.create(
                    messages=[
                        {"role": "system", "content": "You are an expert educator. Each question you generate MUST be short and concise, limited to a maximum of 2 lines. NEVER mention 'Course Outcomes', 'COs', or 'According to CO' within the question text. Return only valid JSON without markdown formatting."},
                        {"role": "user", "content": prompt}
                    ],
                    model="llama-3.1-8b-instant",
                    temperature=0.7,
                    max_tokens=2500,
                )
            except Exception as api_err:
                print(f"API Error on attempt {attempt+1} for {unit_name}: {str(api_err)}")
                time.sleep(2)
                continue
            
            try:
                response_content = response.choices[0].message.content
                if response_content is None:
                    print(f"Empty response from API for {unit_name}")
                    continue
                
                response_text = response_content.strip()
                import re
                
                # 1. Extract JSON array part specifically
                json_match = re.search(r'\[.*\]', response_text, re.DOTALL)
                if json_match:
                    response_text = json_match.group(0)
                
                # 2. Basic cleanup
                response_text = response_text.replace('\n', ' ').replace('\r', ' ').replace('\t', ' ')
                
                # 3. Fix unescaped backslashes in math notation (like \sum) without breaking escaped quotes
                response_text = re.sub(r'\\(?![\\"/bfnrtu])', r'\\\\', response_text)
                
                # More robust error check - look for specific API error keywords ONLY if JSON brackets are missing
                if (not response_text.startswith('[') and not response_text.endswith(']')) and ('"error":' in response_text.lower() or 'limit exceeded' in response_text.lower()):
                    print(f"API returned error for {unit_name}: {response_text[:200]}...")
                    continue
                
                start_idx = response_text.find('[')
                end_idx = response_text.rfind(']') + 1
                if start_idx != -1 and end_idx != 0:
                    json_text = response_text[start_idx:end_idx]
                    try:
                        questions = json.loads(json_text)
                        
                        # Validate and fix question structure
                        validated_questions = []
                        for q in questions:
                            # Ensure all required fields exist
                            if 'question' not in q:
                                continue
                            # Add type if missing
                            if 'type' not in q:
                                q['type'] = question_types[len(validated_questions)] if len(validated_questions) < len(question_types) else 'concept'
                            if 'co' not in q:
                                q['co'] = "CO1"
                            if 'bl' not in q:
                                q['bl'] = "L2"
                            if 'marks' not in q:
                                q['marks'] = 12
                            validated_questions.append(q)
                        
                        unique_questions = []
                        for q in validated_questions:
                            if not is_question_similar(q['question'], all_previous_questions):
                                unique_questions.append(q)
                                all_previous_questions.append(q['question'])
                        
                        if len(unique_questions) == num_questions:
                            return unique_questions
                    except json.JSONDecodeError as je:
                        # Try to fix common JSON issues (single quotes to double quotes)
                        try:
                            import re
                            # Replace single quotes around keys and values with double quotes
                            fixed_json_text = re.sub(r"'([^']*)':", r'"\1":', json_text)  # Fix keys
                            fixed_json_text = re.sub(r": '([^']*)'([,}])", r': "\1"\2', fixed_json_text)  # Fix values
                            questions = json.loads(fixed_json_text)
                            
                            # Validate and fix question structure
                            validated_questions = []
                            for q in questions:
                                # Ensure all required fields exist
                                if 'question' not in q:
                                    continue
                                # Add type if missing
                                if 'type' not in q:
                                    q['type'] = question_types[len(validated_questions)] if len(validated_questions) < len(question_types) else 'concept'
                                # Add marks if missing
                                if 'marks' not in q:
                                    q['marks'] = 12
                                validated_questions.append(q)
                            
                            unique_questions = []
                            for q in validated_questions:
                                if not is_question_similar(q['question'], all_previous_questions):
                                    unique_questions.append(q)
                                    all_previous_questions.append(q['question'])
                            
                            if len(unique_questions) == num_questions:
                                return unique_questions
                        except json.JSONDecodeError:
                            print(f"JSON decode error for {unit_name}: {je}")
                            print(f"Response text: {response_text[:200]}...")
                            continue  # Continue to next attempt
            except json.JSONDecodeError as je:
                print(f"JSON decode error for {unit_name}: {je}")
                print(f"Response text: {response_text[:200]}...")
                continue  # Continue to next attempt
            except Exception as e:
                print(f"Unexpected error parsing response for {unit_name}: {e}")
                continue  # Continue to next attempt
        except Exception as e:
            if "rate_limit" in str(e).lower():
                import streamlit as st
                st.warning(f"Rate limit hit. Waiting 5 seconds before retry...")
                time.sleep(5)
                continue
            if attempt == 4:
                print(f"Failed to generate 12-mark questions for {unit_name}: {e}")
            else:
                time.sleep(2)
    
    return []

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
    
    for history_file in ["generated_questions_history.json", "generated_six_marks_history.json", "generated_twelve_marks_history.json"]:
        if os.path.exists(history_file):
            try:
                with open(history_file, 'r', encoding='utf-8') as f:
                    history = json.load(f)
                    all_questions.extend([q.get("question", "") for q in history.get("questions", [])])
            except:
                pass
    
    return all_questions