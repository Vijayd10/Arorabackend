from flask import Flask, request, jsonify
import ibm_boto3
from ibm_botocore.client import Config
from ibm_watson import AssistantV2
from ibm_cloud_sdk_core.authenticators import IAMAuthenticator
import os
import datetime

app = Flask(__name__)

# --- IBM COS setup ---
cos = ibm_boto3.client(
    's3',
    ibm_api_key_id=os.environ.get("COS_HMAC_KEY_ID"),
    ibm_service_instance_id=None,
    ibm_auth_endpoint="https://iam.cloud.ibm.com/identity/token",
    config=Config(signature_version="oauth"),
    endpoint_url=os.environ.get("COS_ENDPOINT"),
    aws_secret_access_key=os.environ.get("COS_HMAC_SECRET")
)
bucket_name = os.environ.get("COS_BUCKET")

# --- Watson Assistant setup ---
authenticator = IAMAuthenticator(os.environ.get("ASSISTANT_APIKEY"))
assistant = AssistantV2(
    version="2021-06-14",
    authenticator=authenticator
)
assistant.set_service_url(os.environ.get("ASSISTANT_URL"))
assistant_id = os.environ.get("ASSISTANT_ID")

# --- Routes ---
@app.route("/upload", methods=["POST"])
def upload():
    file = request.files.get("file")
    if not file:
        return jsonify({"error": "no file"}), 400

    key = f"screenshots/{datetime.datetime.utcnow().isoformat()}.png"
    cos.upload_fileobj(file, bucket_name, key)
    return jsonify({"message": "uploaded", "key": key})

@app.route("/chat", methods=["POST"])
def chat():
    data = request.json
    text = data.get("message", "")

    # get last uploaded file
    objects = cos.list_objects_v2(Bucket=bucket_name, Prefix="screenshots/")
    if "Contents" not in objects:
        return jsonify({"error": "no screenshots found"}), 404

    latest = max(objects["Contents"], key=lambda x: x["LastModified"])
    latest_key = latest["Key"]

    # generate pre-signed URL for Assistant
    url = cos.generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket_name, "Key": latest_key},
        ExpiresIn=3600
    )

    # send message to Watson Assistant (fixed f-string)
    session = assistant.create_session(assistant_id=assistant_id).get_result()
    response = assistant.message(
        assistant_id=assistant_id,
        session_id=session["session_id"],
        input={
            "message_type": "text",
            "text": f"{text}\nScreenshot: {url}"
        }
    ).get_result()

    return jsonify(response)

# --- Start app ---
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
