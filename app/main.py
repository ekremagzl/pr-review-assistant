import os,hmac,hashlib,fastapi,dotenv,json
dotenv.load_dotenv()
app = fastapi.FastAPI()
@app.post("/webhook")
async def webhook(request: fastapi.Request):
    body = await request.body()
    #1 İmza Kontrolü
    webhook_secret = os.getenv("GITHUB_WEBHOOK_SECRET")
    signature = request.headers.get("X-Hub-Signature-256" , "")
    expected_signature = "sha256=" + hmac.new(webhook_secret.encode(), body, hashlib.sha256).hexdigest()
    compare = hmac.compare_digest(expected_signature, signature)
    if not compare:
        raise fastapi.HTTPException(status_code=401, detail="Invalid signature")

    #2 Olay Türü
    event = request.headers.get("X-Github-Event")
    print("Gelen Olay: ", event)
    if event != "pull_request":
        return {"ok" : True}
    

    return {"ok" : True}