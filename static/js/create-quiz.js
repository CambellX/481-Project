let form_El = document.querySelector("#quiz_form")
let num_of_questions = 0;
let questions_divEl = document.querySelector("#questions")

/*
    Adds a multiple choice question option to the quiz. Makes a new div under the questions and gives a textbox
    for the question text and 4 default options for selection.
*/
function addMultipleChoiceQuestion() {
    const question_number = num_of_questions++
    const newDiv = document.createElement("div")

    //setup
    newDiv.className = "question multiple-choice"
    newDiv.innerHTML = `
        <input type="text" class="question_text" placeholder="Question" required>
        <label>Seconds: <input type="number" class="time_limit" value="20" min="5" max="300" required></label>
        <div class="options"></div>
        <button type="button" class="add_option">Add Option</button>
        <button type="button" class="remove">Delete</button>
    `
    
    const optionsEl = newDiv.querySelector(".options")
    // adds a single option to a questions div
    function add_option() {
        // get the current amount of selections in the question
        const i = optionsEl.children.length
        // append a single option to the html
        const row = document.createElement("div")
        row.innerHTML = `
            <input type="radio" name="correct_${question_number}" value="${i}" required>
            <input type="text" class="q_option" placeholder="Option ${i + 1}" required>
        `
        optionsEl.append(row)
    }

    //add 4 options as a default
    for (let i = 0; i < 4; i++) add_option()

    // make the add and remove buttons work
    newDiv.querySelector(".add_option").onclick = add_option
    newDiv.querySelector(".remove").onclick = ()=>newDiv.remove()

    questions_divEl.appendChild(newDiv)
}
/*
    Adds a text question option to the quiz.
    Also all of this is useless because i found out we only care about mcq
*/
function addTextQuestion() {
    const newDiv = document.createElement("div")
    // 2 classes: question and text.
    newDiv.className = "question short_answer"

    //make the basic elements like an add and remove for answers
    newDiv.innerHTML = `<input type="text" class="question_text" placeholder="Question" required>
    <div class="options"></div>
    <button type="button" class="add_option">Add Answer</button>
    <button type="button" class="remove">Delete</button>
    `

    // new div which will contain all of the answers
    const optionsEl = newDiv.querySelector(".options")

    // adds an answer to the optionsEl
    function add_answer() {
        // creates a new div and appends it to optionsEl
        const row = document.createElement("div")
        // inside the div is another text answer
        row.innerHTML = `
        <input type="text" class="accepted_answer" placeholder="Accepted answer" required>
        `
        optionsEl.append(row)
    }
    add_answer()

    // make the handlers for adding and removing answers
    newDiv.querySelector(".add_option").onclick = add_answer
    newDiv.querySelector(".remove").onclick = ()=>newDiv.remove()

    questions_divEl.appendChild(newDiv)
    
}

/*
    Submits the quiz to /api/create_quiz. The quiz is going to be formatted as JSON  See app.py for more info.
*/

async function submitQuiz() {
    const questions = document.querySelectorAll(".question")

    if (questions.length === 0) {
        alert("Enter at least one question")
        return
    }

    let json = {
        "name": document.querySelector("#quiz_name").value,
        questions: []
    }
    // TODO: Make this work for not just multiple choice
    for (const questionEl of questions) {
        const text = questionEl.querySelector(".question_text").value ?? ""
        const base_info = {text, time_limit: Number(questionEl.querySelector(".time_limit").value)}

        if (questionEl.classList.contains("multiple-choice")) {
            json.questions.push({
                type: "multiple_choice",
                ...base_info, //put in all the base info. TODO: add time_limit to base_info
                choices: [...questionEl.querySelectorAll(".q_option")].map(el => el.value), // select all of the choices mapped to their values
                correct_index: Number(questionEl.querySelector("input[type='radio']:checked").value), //get the checked answer choice
            })
        }
        else if (questionEl.classList.contains("short_answer")) {
            json.questions.push({
                type: "short_answer",
                ...base_info,
                accepted: [...questionEl.querySelectorAll(".accepted_answer")].map(el => el.value)
            })
        }
    }
    try {
        const response = await fetch("/api/create_quiz", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(json)
        })

        if (response.error) {
            document.querySelector("#err").innerText = response.error
        }

        window.location.href="/dashboard"
    }
    catch (err) {document.querySelector("#err").innerText = "An error has occured!"}
}
