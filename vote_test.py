import requests

BASE = "http://127.0.0.1:5000"

def vote(member, anime_id, title):
    entry = {"member_name": member, "anime_id": anime_id, "title": title}
    response = requests.post(BASE + "/api/vote", json=entry)
    print(response.status_code, response.text[:200])

vote("tester", "46474", "Sousou no Frieren")
vote("friend1", "46474", "Sousou no Frieren")
vote("friend2", "48642", "Haru")

response = requests.get(BASE + "/api/votes")
print(response.status_code, response.text[:400])