const categories = document.querySelector("#category")
const import_button = document.querySelector("#import_button")
const quiz_name = document.querySelector("#quiz_name")
const response_message = document.querySelector("#message")
const num_questions = document.querySelector("#num_questions")
const difficulty = document.querySelector("#difficulty")
const type = document.querySelector("#type")
// Open Trivia returns HTML entities (&quot; etc), so decode them
// function decode(str) {
//     const t = document.createElement("textarea");
//     t.innerHTML = str;
//     return t.value;
// }

// get all of the available categories from open-trivia and append it to the category element
async function get_categories() {
    const category_list = await (await fetch("/api/fetch_trivia_categories")).json()

    for (const category of category_list) {
        const option = document.createElement("option")
        option.value = category.id
        option.textContent = category.name
        categories.appendChild(option)
    }
}

// clicking the import button will create a new quiz with all of the info fetched from the qpi
import_button.addEventListener("click", async () => {
    // validate the quiz name
    const name = quiz_name.value.trim()
    if (!name) {
        response_message.textContent = "Add a quiz name!"
        return
    }

    // use the fetch_trivia_questions api to get all premade questions
    const fetch_trivia_response = await fetch("/api/fetch_trivia_questions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            num_questions: Number(num_questions.value),
            category: Number(categories.value) || null, // the value supplied or null if not there
            difficulty: difficulty.value || null,
            type: type.value || null,
        }),
    })
    const fetch_trivia_json = await fetch_trivia_response.json()
    console.log(fetch_trivia_json)

    // check if it actually worked
    if (fetch_trivia_json.error) {
        response_message.textContent = fetch_trivia_json.error
        return
    }

    // create the quiz with the imported stuff
    const create_quiz_res = await fetch("/api/create_quiz", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(
            {
                "name": name,
                "questions": fetch_trivia_json.questions
            }
        ),
    })
    const create_quiz_json = await create_quiz_res.json()

    // check if it worked
    if (create_quiz_json.error) {
        response_message.textContent = create_quiz_json.error
        return
    }

    // redirect back to dashboard
    window.location.href = "/dashboard";
});

get_categories();