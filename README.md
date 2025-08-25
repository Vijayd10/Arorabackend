# Watson POC Backend

## Run locally
```bash
pip install -r requirements.txt
python app.py
```

## Deploy to IBM Code Engine
```bash
ibmcloud ce build create --name watson-build --source .
ibmcloud ce application create --name watson-app --image watson-build --port 8080
```
