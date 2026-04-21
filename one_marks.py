import os
import json
import random
from datetime import datetime
from groq import Groq
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def generate_mcq_questions(units, difficulty, num_questions, question_types, course_outcomes=None, progress_bar=None):
    """Generate MCQ questions with options"""
    from groq import Groq
    client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    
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
    
    questions_per_unit = num_questions // total_units if total_units > 0 else 0
    remaining = num_questions % total_units if total_units > 0 else 0
    
    # helper for distribution
    def get_types(diff, count):
        diff = diff.lower()
        if diff == "easy":
            pool = ['concept'] * 5 + ['scenario'] * 3 + ['application'] * 2
        elif diff == "medium":
            pool = ['concept'] * 4 + ['scenario'] * 4 + ['application'] * 2
        else: # hard
            pool = ['concept'] * 4 + ['scenario'] * 5 + ['application'] * 1
        return random.sample(pool, count) if len(pool) >= count else [random.choice(pool) for _ in range(count)]

    question_idx = 0
    
    for idx, (unit_name, unit_content) in units_enum:
        num_q = questions_per_unit + (1 if idx < remaining else 0)
        
        # Determine difficulty for this unit
        current_difficulty = "medium"
        if isinstance(difficulty, dict):
            current_difficulty = difficulty.get(unit_name, "medium")
        elif isinstance(difficulty, str):
            current_difficulty = difficulty
            
        # Determine types for this unit based on ITS difficulty
        # (Ignoring global question_types argument if using per-unit logic, 
        # or just overriding it. Safeguard: if question_types is passed but we want unit logic, we use unit logic)
        unit_types = get_types(current_difficulty, num_q)
        
        # question_idx += num_q # Not needed if we generate types locally
        
        if progress_bar:
            progress_bar.progress((idx + 1) / len(units), f"Generating MCQs from {unit_name}...")
        
        type_dist = {}
        for qt in unit_types:
            type_dist[qt] = type_dist.get(qt, 0) + 1
        
        dist_parts = []
        if type_dist.get('concept', 0) > 0:
            dist_parts.append(f"{type_dist['concept']} concept-based")
        if type_dist.get('scenario', 0) > 0:
            dist_parts.append(f"{type_dist['scenario']} scenario-based")
        if type_dist.get('application', 0) > 0:
            dist_parts.append(f"{type_dist['application']} application-based")
        
        distribution = " and ".join(dist_parts)
        
        co_context = ""
        if course_outcomes:
            co_context = "\nUse these Course Outcomes (COs) and target Bloom's Levels (BLs) if applicable:\n"
            for co_code, co_details in course_outcomes.items():
                co_context += f"- {co_code}: {co_details.get('description', '')} (Target: {co_details.get('level', 'L2')})\n"
        
        # Expanded starters for MCQs
        mcq_starters = ("What", "Which", "Consider", "Identify", "Determine", "Calculate", "Evaluate", "In the context of", "According to", "How does", "If a system", "Choose the", "When using", "Which of the following", "Under what condition", "Recall", "State", "Recognize", "Point out", "Select", "Classify", "Outline", "Compare", "Summarize", "Explain the significance of", "Differentiate between")

        prompt = f"""Generate exactly {num_q} unique multiple-choice questions from:
{unit_name}: {unit_content}
{co_context}

Requirements:
- Difficulty: {current_difficulty}
- Distribution: {distribution}
- Each question must be short and crisp (MAX 2 lines/sentences)
- Each question must have 4 options (A, B, C, D)
- DO NOT provide correct answer
- MANDATORY DIVERSITY: NEVER start two questions with the same word.
- Use varied question starters from this list: {', '.join(mcq_starters)}
- Avoid repetitive patterns like "What is..." or "Which of the..."
- For mathematical topics: Include numerical problems, formulas, theorems, and calculations
- For theoretical topics: Focus on concepts, definitions, and applications
- BLOOM'S LEVEL KEYWORDS:
  * L1 (Remember): Define, List, Identify, Recall, Name, State, Label, Write, Recognize, Match, Memorize
  * L2 (Understand): Explain, Describe, Summarize, Interpret, Classify, Compare, Discuss, Illustrate, Differentiate, Paraphrase
- BLOOM'S LEVEL CONSTRAINT:
  * L1 (Remember): For factual recall, direct definitions, and identification.
  * L2 (Understand): For explaining concepts or interpreting behavior.
  * NEVER use L3-L6 for MCQs.
- Assign the most appropriate CO and BL based on the action verb used.
- CRITICAL: DO NOT mention "According to CO..." or any Course Outcome labels (like CO1, CO2) WITHIN the question text itself. Keep questions focused purely on the subject matter.

Return ONLY valid JSON (no markdown, no extra text):
[
    {{
        "question": "Question text?",
        "options": {{
            "A": "Option A",
            "B": "Option B",
            "C": "Option C",
            "D": "Option D"
        }},
        "answer": "B",
        "type": "concept/scenario/application",
        "co": "CO1",
        "bl": "L1"
    }}
]"""
        
        for attempt in range(5):
            try:
                # Add delay to avoid rate limits
                import time
                time.sleep(2)
                
                try:
                    response = client.chat.completions.create(
                        messages=[
                            {"role": "system", "content": "You are an expert educator creating diverse MCQ questions. Each question MUST be short and crisp, limited to a maximum of 2 lines. NEVER mention 'Course Outcomes', 'COs', or 'According to CO' within the question text. Return only valid JSON without markdown formatting."},
                            {"role": "user", "content": prompt}
                        ],
                        model="llama-3.1-8b-instant",
                        temperature=0.7,
                        max_tokens=4000,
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
                    # We look for backslashes that are NOT followed by a valid JSON escape char (", \, /, b, f, n, r, t, u)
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
                                if 'question' not in q or 'options' not in q:
                                    continue
                                # Ensure options is a dict, not a string
                                if not isinstance(q['options'], dict):
                                    continue
                                # Add default values for missing fields
                                if 'type' not in q:
                                    q['type'] = unit_types[len(validated_questions)] if len(validated_questions) < len(unit_types) else 'concept'
                                if 'co' not in q:
                                    q['co'] = "CO1"
                                if 'bl' not in q:
                                    q['bl'] = "L2"
                                validated_questions.append(q)
                                                
                            unique_questions = []
                            for q in validated_questions:
                                if not is_question_similar(q['question'], all_previous_questions):
                                    unique_questions.append(q)
                                    all_previous_questions.append(q['question'])
                                                
                            # Accept if we have enough unique questions (exact match or more)
                            if len(unique_questions) >= num_q:
                                all_questions.extend(unique_questions[:num_q])
                                break
                            # Partial fallback: if history is very large and blocks uniqueness,
                            # accept whatever unique questions we got on the last attempt
                            elif attempt == 4 and len(unique_questions) > 0:
                                all_questions.extend(unique_questions)
                                break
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
                                    if 'question' not in q or 'options' not in q:
                                        continue
                                    # Ensure options is a dict, not a string
                                    if not isinstance(q['options'], dict):
                                        continue
                                    # Add type if missing
                                    if 'type' not in q:
                                        q['type'] = unit_types[len(validated_questions)] if len(validated_questions) < len(unit_types) else 'concept'
                                    validated_questions.append(q)
                                                    
                                unique_questions = []
                                for q in validated_questions:
                                    if not is_question_similar(q['question'], all_previous_questions):
                                        unique_questions.append(q)
                                        all_previous_questions.append(q['question'])
                                                    
                                if len(unique_questions) >= num_q:
                                    all_questions.extend(unique_questions[:num_q])
                                    break
                                elif attempt == 4 and len(unique_questions) > 0:
                                    all_questions.extend(unique_questions)
                                    break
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
                    print(f"Failed to generate MCQs for {unit_name}: {e}")
                else:
                    time.sleep(2)
    
    return all_questions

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

# File to store generated questions history
QUESTIONS_HISTORY_FILE = "generated_six_marks_history.json"

# Define the 5 units from the comprehensive syllabus
UNITS = {
    "UNIT I": "INTRODUCTION TO MACHINE LEARNING (9 Hrs) - Machine Learning Fundamentals - Types of Machine Learning - Supervised, Unsupervised, Reinforcement - The Machine Learning process. Terminologies in ML - Testing ML algorithms: Overfitting, Training, Testing and Validation Sets - Confusion matrix - Accuracy metrics - ROC Curve - Basic Statistics: Averages, Variance and Covariance, The Gaussian - The Bias-Variance trade off - Applications of Machine Learning",
    
    "UNIT II": "SUPERVISED LEARNING (9 Hrs) - Regression: Linear Regression - Multivariate Regression - Classification: Linear Discriminant Analysis, Logistic Regression - K-Nearest Neighbor classifier. Decision Tree based methods for classification and Regression - Ensemble methods",
    
    "UNIT III": "UNSUPERVISED LEARNING (9 Hrs) - Clustering - K-Means clustering, Hierarchical clustering - The Curse of Dimensionality - Dimensionality Reduction - Principal Component Analysis (PCA) - Probabilistic PCA - Independent Components analysis (ICA)",
    
    "UNIT IV": "ARTIFICIAL NEURAL NETWORKS AND KERNEL MACHINES (9 Hrs) - Perceptron - Multilayer perceptron - Back Propagation - Initialization, Training and Validation Support Vector Machines (SVM) as a linear and non-linear classifier - Limitations of SVM",
    
    "UNIT V": "PROBABILISTIC GRAPHICAL MODELS (9 Hrs) - Bayesian Networks - Learning Naive Bayes classifiers - Markov Models - Hidden Markov Models - Sampling - Basic sampling methods - Monte Carlo - Reinforcement Learning"
}

def load_question_history():
    """Load previously generated questions from history file"""
    if os.path.exists(QUESTIONS_HISTORY_FILE):
        try:
            with open(QUESTIONS_HISTORY_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"Warning: Could not load question history: {e}")
            return {"questions": [], "count": 0}
    return {"questions": [], "count": 0}

def save_question_history(history):
    """Save generated questions to history file"""
    try:
        with open(QUESTIONS_HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(history, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Warning: Could not save question history: {e}")

def is_question_similar(new_question, existing_questions, similarity_threshold=0.65):
    """Check if a question is too similar to existing questions"""
    new_q_lower = new_question.lower()
    new_words = set(new_q_lower.split())
    
    for existing_q in existing_questions:
        existing_q_lower = existing_q.lower()
        existing_words = set(existing_q_lower.split())
        
        # Calculate Jaccard similarity
        if len(new_words) > 0 and len(existing_words) > 0:
            intersection = new_words.intersection(existing_words)
            union = new_words.union(existing_words)
            similarity = len(intersection) / len(union)
            
            if similarity >= similarity_threshold:
                return True
    
    return False

def get_previous_questions_text(history, unit_name=None):
    """Get text of previously generated questions, optionally filtered by unit"""
    questions_text = []
    for entry in history.get("questions", []):
        if unit_name is None or entry.get("unit") == unit_name:
            questions_text.append(entry.get("question", ""))
    return questions_text

def generate_six_marks_for_unit(unit_name, unit_content, difficulty, question_history, num_questions, question_types, max_retries=5):
    """Generate 6-mark questions for a specific unit using Groq API with retry mechanism and duplicate checking"""
    
    # Get previously generated questions for this unit
    previous_questions = get_previous_questions_text(question_history, unit_name)
    
    # Build distribution string from question_types list
    type_counts = {}
    for qtype in question_types:
        type_counts[qtype] = type_counts.get(qtype, 0) + 1
    
    distribution_parts = []
    if type_counts.get('concept', 0) > 0:
        distribution_parts.append(f"{type_counts['concept']} concept-based question(s)")
    if type_counts.get('scenario', 0) > 0:
        distribution_parts.append(f"{type_counts['scenario']} scenario-based question(s)")
    if type_counts.get('application', 0) > 0:
        distribution_parts.append(f"{type_counts['application']} application-based question(s)")
    
    distribution = " and ".join(distribution_parts)
    
    # Vary question starters
    question_starters = [
        "Explain", "Describe", "Discuss", "Analyze", "Compare", "Illustrate", 
        "Elaborate", "Examine", "Differentiate", "Demonstrate", "Evaluate",
        "Outline", "Justify", "Interpret", "Derive", "Formulate"
    ]
    
    # Build context about previous questions
    previous_context = ""
    if previous_questions:
        previous_context = f"\n\nPREVIOUSLY GENERATED QUESTIONS TO AVOID (DO NOT repeat or create similar questions):\n"
        for i, pq in enumerate(previous_questions[-15:], 1):  # Show last 15 questions
            previous_context += f"{i}. {pq}\n"
    
    prompt = f"""Generate exactly {num_questions} COMPLETELY NEW and UNIQUE 6-mark questions from the following syllabus unit:

{unit_name}: {unit_content}

CRITICAL REQUIREMENTS:
- Difficulty level: {difficulty}
- Distribution: {distribution}
- These are 6-mark questions (worth 6 marks each)
- Questions should be short and crisp (MUST BE MAX 2 lines)
- Questions should require detailed explanations, diagrams, algorithms, or derivations
- Questions MUST be completely different from any previously generated questions{previous_context}

DIVERSITY REQUIREMENTS (MANDATORY):
- NEVER start two questions with the same word (avoid repeated "Explain", "Describe", "What", etc.)
- Use varied question starters: {', '.join(question_starters[:10])}, etc.
- Mix question formats: explanations, comparisons, derivations, algorithm descriptions, practical applications
- For concept-based: Ask for detailed explanations of theories, algorithms, or mathematical foundations (keep it short)
- For scenario-based: Create realistic ML problems requiring multi-step solutions
- For application-based: Focus on implementing algorithms, solving practical problems with steps

EXAMPLES OF GOOD 6-MARK QUESTIONS:
- "Explain the working principle of K-Means clustering algorithm with a suitable example and diagram."
- "Derive the cost function for linear regression and explain how gradient descent optimizes it."
- "Compare and contrast supervised and unsupervised learning with real-world applications."

AVOID THESE PATTERNS:
- "Explain the concept of..." (if already used)
- "What is..." (too simple for 6 marks)
- "Define..." (too simple for 6 marks)

Return ONLY a valid JSON array with this exact format:
[
    {{
        "question": "Question text here?",
        "marks": 6,
        "type": "concept/scenario/application"
    }}
]

Make each question completely unique in structure and starting words."""

    for attempt in range(max_retries):
        try:
            chat_completion = client.chat.completions.create(
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert Machine Learning educator. Each question you generate MUST be short and concise, restricted to a maximum of 2 lines. Always return valid JSON format and generate unique questions different from history."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                model="llama-3.1-8b-instant",
                temperature=1.3,
                max_tokens=2000,
                top_p=0.95,
            )
            
            response_text = chat_completion.choices[0].message.content.strip()
            
            # Clean response text - remove any control characters
            import re
            # Remove markdown code blocks if present
            response_text = re.sub(r'```json\s*|```\s*', '', response_text)
            
            # Handle common JSON breaking characters
            # Escape backslashes first to avoid invalid escape sequences
            response_text = response_text.replace('\\', '\\\\')
            response_text = response_text.replace('\n', ' ').replace('\r', ' ').replace('\t', ' ')
            
            # Extract JSON from response (in case there's extra text)
            start_idx = response_text.find('[')
            end_idx = response_text.rfind(']') + 1
            if start_idx != -1 and end_idx != 0:
                json_text = response_text[start_idx:end_idx]
                questions = json.loads(json_text)
                
                # Validate we got the right number of questions
                if len(questions) != num_questions:
                    print(f"Warning: Got {len(questions)} questions, need {num_questions}. Retrying...")
                    continue
                
                # Check for duplicates against history
                all_previous_questions = get_previous_questions_text(question_history)
                unique_questions = []
                
                for q in questions:
                    if not is_question_similar(q['question'], all_previous_questions):
                        unique_questions.append(q)
                    else:
                        print(f"Warning: Detected similar question, filtering out...")
                
                if len(unique_questions) == num_questions:
                    print(f"Successfully generated {num_questions} unique question(s)")
                    return unique_questions
                else:
                    print(f"Warning: Only {len(unique_questions)}/{num_questions} questions are unique. Retrying...")
                    continue
            else:
                print(f"Warning: Could not find valid JSON. Retrying... (Attempt {attempt + 1}/{max_retries})")
                continue
                
        except Exception as e:
            print(f"Warning: Error on attempt {attempt + 1}/{max_retries}: {e}")
            if attempt < max_retries - 1:
                print("  Retrying...")
                continue
            else:
                print(f"Failed to generate questions for {unit_name} after {max_retries} attempts")
                return []
    
    return []

def generate_exam(difficulty):
    """Generate 8 six-mark questions (Q11-Q18) with specified distribution"""
    
    # Load question history
    question_history = load_question_history()
    total_previous = len(question_history.get("questions", []))
    
    # Define question type distribution based on difficulty
    if difficulty == "easy":
        question_types = ['concept'] * 4 + ['scenario'] * 3 + ['application'] * 1
    elif difficulty == "medium":
        question_types = ['concept'] * 4 + ['scenario'] * 4
    else:  # hard
        question_types = ['concept'] * 3 + ['scenario'] * 4 + ['application'] * 1
    
    # Shuffle to randomize distribution
    random.shuffle(question_types)
    
    print(f"\n{'='*60}")
    print(f"  Machine Learning Six Mark Questions - {difficulty.upper()} Level")
    print(f"{'='*60}")
    print(f"Previously generated questions: {total_previous}")
    if difficulty == "easy":
        print(f"Distribution: 4 Concept + 3 Scenario + 1 Application (Randomized)")
    elif difficulty == "medium":
        print(f"Distribution: 4 Concept + 4 Scenario (Randomized)")
    else:
        print(f"Distribution: 3 Concept + 4 Scenario + 1 Application (Randomized)")
    print(f"{'='*60}\n")
    print("Generating questions... Please wait...\n")
    
    all_questions = []
    
    # Unit distribution: Units I, II, III have 2 questions each, Units IV, V have 1 each
    unit_question_count = {
        "UNIT I": 2,
        "UNIT II": 2,
        "UNIT III": 2,
        "UNIT IV": 1,
        "UNIT V": 1
    }
    
    # Assign question types to each unit
    question_idx = 0
    unit_question_types = {}
    for unit_name, count in unit_question_count.items():
        unit_question_types[unit_name] = question_types[question_idx:question_idx + count]
        question_idx += count
    
    # Generate questions from each unit
    for unit_name, unit_content in UNITS.items():
        num_questions = unit_question_count[unit_name]
        types_for_unit = unit_question_types[unit_name]
        print(f"\nGenerating {num_questions} question(s) from {unit_name} ({', '.join(types_for_unit)})...")
        questions = generate_six_marks_for_unit(unit_name, unit_content, difficulty, question_history, num_questions, types_for_unit)
        
        if questions and len(questions) == num_questions:
            all_questions.extend(questions)
        else:
            print(f"\nERROR: Failed to generate {num_questions} question(s) from {unit_name}")
            print("Please run the script again.")
            return
    
    # Validate total count
    if len(all_questions) != 8:
        print(f"\nERROR: Generated {len(all_questions)} questions instead of 8.")
        print("Please run the script again.")
        return
    
    # Keep questions in unit order
    # Unit I: Q11-12, Unit II: Q13-14, Unit III: Q15-16, Unit IV: Q17, Unit V: Q18
    
    # Display questions
    print("\n" + "="*60)
    print("  GENERATED SIX MARK QUESTIONS")
    print("="*60 + "\n")
    
    for idx, q in enumerate(all_questions, 11):
        print(f"Q{idx}. {q['question']} ({q.get('marks', 6)} marks)")
        print()
    
    print("="*60)
    print(f"Total Questions Generated: {len(all_questions)}/8")
    print("="*60)
    
    # Save questions to history
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    unit_names = list(UNITS.keys())
    
    # Map questions to units
    question_unit_map = []
    for unit_name, count in unit_question_count.items():
        for _ in range(count):
            question_unit_map.append(unit_name)
    
    for idx, q in enumerate(all_questions):
        question_entry = {
            "question": q['question'],
            "marks": q.get('marks', 6),
            "type": q['type'],
            "unit": question_unit_map[idx],
            "difficulty": difficulty,
            "generated_at": timestamp,
            "question_number": idx + 11
        }
        question_history["questions"].append(question_entry)
    
    question_history["count"] = len(question_history["questions"])
    save_question_history(question_history)
    
    print(f"\nQuestions saved to {QUESTIONS_HISTORY_FILE}")
    print(f"Total questions in history: {question_history['count']}")

def main():
    """Main function to run the six-mark question generator"""
    
    print("\n" + "="*60)
    print("  MACHINE LEARNING SIX MARK QUESTION GENERATOR")
    print("  Course: EBCS22015")
    print("="*60)
    
    print("\nSelect Difficulty Level:")
    print("1. Easy   (4 Concept + 3 Scenario + 1 Application)")
    print("2. Medium (4 Concept + 4 Scenario)")
    print("3. Hard   (3 Concept + 4 Scenario + 1 Application)")
    
    while True:
        choice = input("\nEnter your choice (1/2/3): ").strip()
        
        if choice == "1":
            difficulty = "easy"
            break
        elif choice == "2":
            difficulty = "medium"
            break
        elif choice == "3":
            difficulty = "hard"
            break
        else:
            print("Invalid choice! Please enter 1, 2, or 3.")
    
    # Generate the exam
    generate_exam(difficulty)
    
    # Ask if user wants to generate more
    print("\n")
    regenerate = input("Do you want to generate another set? (yes/no): ").strip().lower()
    if regenerate in ['yes', 'y']:
        main()
    else:
        print("\nThank you for using Six Mark Question Generator!")

if __name__ == "__main__":
    main()
