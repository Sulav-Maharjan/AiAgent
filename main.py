from dotenv import load_dotenv
from typing import Annotated, List 
from langgraph.graph import StateGraph, START, END
from langgraph.graph import add_messages
from typing_extensions import TypedDict
from langchain.chat_models import init_chat_model
from pydantic import BaseModel, Field # pydantic is also rule for data validation and parsing, which is useful for ensuring the integrity of the state data
from web_operation import serp_search, reddit_search_api, reddit_post_retrieval
from prompts import (
    get_reddit_analysis_messages,
    get_google_analysis_messages,
    get_bing_analysis_messages,
    get_reddit_url_analysis_messages,
    get_synthesis_messages
)

load_dotenv()

llm = init_chat_model("gpt-4o")


class State(TypedDict): ## the rules/reciepe to make a dish
    message: Annotated[list, add_messages]
    user_questions: str | None
    google_results: str | None
    bing_results: str | None
    reddit_results: str | None
    selected_reddit_urls: list[str] | None
    google_analysis: str | None
    bing_analysis: str | None
    reddit_analysis: str | None
    final_answer: str | None

# this will give the ans in structure format which is easy to read and understand for the user, also it will be more organized and clear.
class RedditURLAnalysis(BaseModel):
    selected_urls: List[str] = Field(description="List of Reddit URLs that contain valuable information for answering the user's question")

def google_search(state: State):
    user_question = state.get("user_question", "")
    print(f"searching google for: {user_question}")

    google_results = serp_search(user_question, engine="google")
    
    return {"google_results": google_results} 


def reddit_search(state: State):
   user_question = state.get("user_question", "")
   print(f"Searching Reddit for: {user_question}")
   
   reddit_results = reddit_search_api(keyword=user_question)
   print(reddit_results)
   return {"reddit_results": reddit_results}


def bing_search(state: State):
    user_question = state.get("user_question", "")
    print(f"Searching Bing for: {user_question}")

    bing_results = serp_search(user_question, engine="bing")

    return {"bing_results": bing_results}


def analyze_reddit_post(state: State):
    user_question = state.get("user_question", "")
    reddit_results = state.get("reddit_results", "")

    if not reddit_results:
        return {"selected_reddit_urls": []}

    structured_llm = llm.with_structured_output(RedditURLAnalysis)
    messages = get_reddit_url_analysis_messages(user_question, reddit_results)

    try:
        analysis = structured_llm.invoke(messages)
        selected_urls = analysis.selected_urls

        print("Selected URLs:")
        for i, url in enumerate(selected_urls, 1):
            print(f"   {i}. {url}")

    except Exception as e:
        print(e)
        selected_urls = []

    return {"selected_reddit_urls": selected_urls}


# we have to retrieve reddit only cuz reddit isnt a search engine, it has post, comment and more so we have to retrieve the data from reddit and then analyze it, but google and bing are search engine so we can directly analyze the search results without retrieving any data. 
def retrieve_reddit_post(state: State):
    print("Getting reddit post comments")

    selected_urls = state.get("selected_reddit_urls", [])

    if not selected_urls:
        return {"reddit_post_data": []}

    print(f"Processing {len(selected_urls)} Reddit URLs")

    reddit_post_data = reddit_post_retrieval(selected_urls)

    if reddit_post_data:
        print(f"Successfully got {len(reddit_post_data)} posts")
    else:
        print("Failed to get post data")
        reddit_post_data = []

    print(reddit_post_data)
    return {"reddit_post_data": reddit_post_data}



def analyze_google_results(state: State):
    print("Analyzing google search results")

    user_question = state.get("user_question", "")
    google_results = state.get("google_results", "")

    messages = get_google_analysis_messages(user_question, google_results)
    reply = llm.invoke(messages)

    return {"google_analysis": reply.content}


def analyze_reddit_results(state: State):
    print("Analyzing reddit search results")

    user_question = state.get("user_question", "")
    reddit_results = state.get("reddit_results", "")
    reddit_post_data = state.get("reddit_post_data", "")

    messages = get_reddit_analysis_messages(user_question, reddit_results, reddit_post_data)
    reply = llm.invoke(messages)

    return {"reddit_analysis": reply.content}


def analyze_bing_results(state: State):
    print("Analyzing bing search results")

    user_question = state.get("user_question", "")
    bing_results = state.get("bing_results", "")

    messages = get_bing_analysis_messages(user_question, bing_results)
    reply = llm.invoke(messages)

    return {"bing_analysis": reply.content}


def synthesize_final_answer(state: State):
    print("Combine all results together")

    user_question = state.get("user_question", "")
    google_analysis = state.get("google_analysis", "")
    bing_analysis = state.get("bing_analysis", "")
    reddit_analysis = state.get("reddit_analysis", "")

    messages = get_synthesis_messages(
        user_question, google_analysis, bing_analysis, reddit_analysis
    )

    reply = llm.invoke(messages)
    final_answer = reply.content

    return {"final_answer": final_answer, "messages": [{"role": "assistant", "content": final_answer}]}


graph_builder = StateGraph(State)

graph_builder.add_node("google_search", google_search)
graph_builder.add_node("reddit_search", reddit_search)
graph_builder.add_node("bing_search", bing_search)
graph_builder.add_node("analyze_reddit_post", analyze_reddit_post)
graph_builder.add_node("retrieve_reddit_post", retrieve_reddit_post)
graph_builder.add_node("analyze_google_results", analyze_google_results)
graph_builder.add_node("analyze_reddit_results", analyze_reddit_results)
graph_builder.add_node("analyze_bing_results", analyze_bing_results)
graph_builder.add_node("synthesize_final_answer", synthesize_final_answer)

graph_builder.add_edge(START, "google_search")
graph_builder.add_edge(START, "reddit_search")
graph_builder.add_edge(START, "bing_search")

graph_builder.add_edge("google_search", "analyze_reddit_post")
graph_builder.add_edge("reddit_search", "analyze_reddit_post")
graph_builder.add_edge("bing_search", "analyze_reddit_post")

graph_builder.add_edge("retrieve_reddit_post", "analyze_google_results")
graph_builder.add_edge("retrieve_reddit_post", "analyze_reddit_results")
graph_builder.add_edge("retrieve_reddit_post", "analyze_bing_results")

graph_builder.add_edge("analyze_google_results", "synthesize_final_answer")
graph_builder.add_edge("analyze_reddit_results", "synthesize_final_answer")
graph_builder.add_edge("analyze_bing_results", "synthesize_final_answer")

graph_builder.add_edge("synthesize_final_answer", END)

graph = graph_builder.compile() # this will run/execute the graph, starting from the START node 

def run_chat_bot():
    print("Multi-search chatbot ")
    print("type 'exit' to quit\n")

    while True:
        user_input = input("Ask me anything: ")
        if user_input.lower() == "exit":
            print("Goodbye!")
            break

       ## the actuall ingredients for the dish
        state = {

            "message": [{"role": "user", "content": user_input}],
            "user_questions": None,
            "google_results": None,
            "bing_results": None,
            "reddit_results": None,
            "selected_reddit_urls": None,
            "reddit_post_data": None,
            "google_analysis": None,
            "bing_analysis": None,
            "reddit_analysis": None,
            "final_answer": None
        }

        print("\nstarting parallel research...")
        print("launching google reddit and bing searches...\n")
        final_state = graph.invoke(state)

        if final_state.get("final_answer"):
            print(f"\nFinal Answer:\n{final_state.get('final_answer')}\n")

        print("-" * 80)

if __name__ == "__main__":
    run_chat_bot()
           