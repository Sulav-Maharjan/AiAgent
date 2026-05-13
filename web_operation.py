import os
from dotenv import load_dotenv
import requests
from urllib.parse import quote_plus # change normaal tex into URL. Eg: what is AI -> what + is + AI. also url cant have space or special char it also handles that
from snapshot_operations import download_snapshot, poll_snapshot_status
# download_snapshot brings the data from bright data to your computer after data is ready(snapshots)
# poll_snaopshot_status checks the status of snapshot until it is ready. it returns true if snapshot is ready and false if snapshot is failed or timeout


load_dotenv()

# " _ " at start means private function which is only used inside this file. also called helper function
def _make_api_request(url, **kwargs):
    api_key = os.getenv("BRIGHTDATA_API_KEY")

    # every api request needs a header. to identify who am i and what im sending
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json", # tells what kind of data im sending. in this case json
    }

    try:
        response = requests.post(url, headers=headers, **kwargs)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e: # this catches all error request
        print(f"API request failed: {e}")
        return None
    except Exception as e:
        print(f"unknown error: {e}")
        return None
    
    
    # serp search means to search data in any search engine using bright data
def serp_search(query, engine="google"):   
    if engine == "google":
        base_url = "https://www.google.com/search" # base_url means the main address of any websites. rn search engine
    elif engine == "bing":
        base_url = "https://www.bing.com/search"
    else:
        raise ValueError(f"Unsupported search engine: {engine}")
    
    url="https://api.brightdata.com/request"

    # payload is the data that we send to bright data
    payload = {
        "zone": "ai_agent", # set up of bright data  
        "url": f"{base_url}?q={quote_plus(query)}&brd_json=1", # this build complete url for search engine 
        "format": "raw" # tell bright data how to retuern the dataa   
    }

    full_response = _make_api_request(url, json=payload) # why jason cause API only understands json data
    if not full_response:
        return None
    
    # the data we extract from bright data, which is very big so we only extract the data whaat wee need
    extracted_data = {
        "knowledge": full_response.get("knowledge", {}), # the info box that we see on right side when we search something in google
        "organic": full_response.get("organic", []), # organic means the results that we see in blue links when we search something in google
    }
    return extracted_data

# this is also private function which only works inside this file only
def _trigger_and_download_snapshot(trigger_url, params, data, operation_name="operation"):
    trigger_result = _make_api_request(trigger_url, params=params, json=data)
    if not trigger_result:
        return None
    
    snapshot_id = trigger_result.get("snapshot_id")
    if not snapshot_id:
        return None
    
    
    if not poll_snapshot_status(snapshot_id):
        return None

    raw_data = download_snapshot(snapshot_id)
    return raw_data
    

def reddit_search_api(keyword, date="All time", sort_by="Hot", num_of_posts=75): # " Hot " means most popular post in reddit. 
    trigger_url="https://api.brightdata.com/datasets/v3/trigger"
    
    # settingss and configuration for reddit search. tells bright data what data to collect from reddit and how to collect it
    params = {
        "dataset_id": "gd_lvz8ah06191smkebj4", # reddit post dataset id in bright data. this dataset is already set up by bright data team to search reddit posts. we just need to tell them what keyword and how to search
        "include_errors": "true",
        "type": "discover_new", # tells discover new post from reddit that match the " keyword " that we want to search
        "discover_by": "keyword" # how to search in reddit by "keyword"
    }

    # tells bright data what data to collect/search from reddit
    data = [
        {
            "keyword": keyword,
            "date": date,
            "sort_by": sort_by,
            "num_of_posts": num_of_posts,
        }
    ]

    raw_data = _trigger_and_download_snapshot(
        trigger_url, params, data, operation_name="reddit"
    )

    if not raw_data:
        return None
    
    parsed_data = []
    for post in raw_data:
        parsed_post = {
            "title": post.get("title"),
            "url": post.get("url")
        }
        parsed_data.append(parsed_post)

    return {"parsed_posts": parsed_data, "total_found": len(parsed_data)}

# for reddit comment
def reddit_post_retrieval(urls, days_back=10, load_all_replies=False, comment_limit=""):
    if not urls:
        return None
    
    trigger_url="https://api.brightdata.com/datasets/v3/trigger"

    params = {
        "dataset_id": "gd_lvzdpsdlw09j6t702", # reddit comment dataset id in bright data
        "include_errors": "true", 
    }

    data = [
        {
            "url": url,
            "days_back": days_back,
            "load_all_replies": load_all_replies,
            "comment_limit": comment_limit,
        }
        for url in urls
    ]

    raw_data = _trigger_and_download_snapshot(
        trigger_url, params, data, operation_name="reddit comments"
    )
    if not raw_data:
        return None

    # we dont want the whole data that we get from bright data, so we parse the dataa to take what we need
    parsed_comments = []
    for comment in raw_data:
        parsed_comment = {
            "comment_id": comment.get("comment_id"),
            "content": comment.get("comment"),
            "date": comment.get("date_posted"),
        }
        parsed_comments.append(parsed_comment)

    return {"comments": parsed_comments, "total_retrieved": len(parsed_comments)}