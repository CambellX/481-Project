from __future__ import annotations # had to add this so it runs on older python versions (3.9)
import json
import requests
import random
import html

OPEN_TRIVIA_BASE_URL = "https://opentdb.com"
CATEGORIES_KEY = "trivia_categories"
VALID_DIFFICULTY = {"easy", "medium", "hard"}
VALID_TYPES = {"multiple"}

def get_open_trivia_categories() -> list:
    response = requests.get(f"{OPEN_TRIVIA_BASE_URL}/api_category.php")
    categories = response.json()
    return categories.get(CATEGORIES_KEY, [])

# Returns a string error if bad input, None if its good
def validate_trivia_parameters(input_json: dict) -> str | None:

    amount = input_json.get('num_questions')
    # check if amount is in bounds
    if not (1 <= amount <= 50) or not amount or not isinstance(amount, int):
        return "Number of questions must be an int between 1 and 50!"

    # category is optional
    category_id = input_json.get('category')
    if category_id is not None and not isinstance(category_id, int):
        return "Invalid category!"

    # diff is optional
    difficulty = input_json.get('difficulty')
    if difficulty is not None and difficulty not in VALID_DIFFICULTY:
        return "Invalid difficulty!"

    #type is multiple choice only for our case (but optional in opentrivia)
    question_type = input_json.get('type')
    if question_type not in VALID_TYPES:
        return "Invalid question type!"

    return None

# https://opentdb.com/api_config.php
# example url: https://opentdb.com/api.php?amount=10&category=15&difficulty=medium&type=multiple
def fetch_trivia_question(number_of_questions: int, category_id: int, difficulty: str, type: str) -> list[dict] | None:

    # if the parameter is null, then its ignored
    parameters = {
        "amount": number_of_questions,
        "category": category_id,
        "difficulty": difficulty,
        "type": type
    }

    
    response = requests.get(f"{OPEN_TRIVIA_BASE_URL}/api.php", params=parameters)
    data = response.json()

    # resposne code 5 = rate. Anything other than 0 = error
    if data.get("response_code") != 0:
        return None

    questions = []
    # sample format:
    # {"type":"multiple","difficulty":"medium","category":"Entertainment: Video Games","question":"In Overwatch, what is L&uacute;cio&#039;s full name?","correct_answer":"L&uacute;cio Correia Dos Santos","incorrect_answers":["L&uacute;cio Luiz L&oacute;s Guilherme","L&uacute;cio Jo&atilde;o Lucas","L&uacute;cio Chupar Prima"]}
    # html charsa needs to be unescaped
    for question in data.get("results", []):
        # set options to the first answer
        correct = html.unescape(question["correct_answer"])
        options = [correct]

        # go through the incorrect answers and add them to the array
        for raw in question.get("incorrect_answers", []):
            choice = html.unescape(raw)
            options.append(choice)

        # shuffle the answers around
        random.shuffle(options)

        # add the question to the questions list
        questions.append({
            "text": html.unescape(question["question"]),
            "choices": options,
            "correct_index": options.index(correct),  # find it after the shuffle
            "time_limit": 30,
        })
    return questions


        


