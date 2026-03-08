"""Quick diagnostic: test AWS credentials, Bedrock access, Nova models."""
import boto3
import json
import sys

print("=" * 60)
print("  AMAZON NOVA AI DIAGNOSTIC")
print("=" * 60)

# 1. AWS Credentials
print("\n[1] AWS Credentials")
try:
    sts = boto3.client("sts")
    identity = sts.get_caller_identity()
    print(f"    Account : {identity['Account']}")
    print(f"    ARN     : {identity['Arn']}")
    print("    Status  : ✅ OK")
except Exception as e:
    print(f"    Status  : ❌ FAILED — {e}")
    print("\n⚠ Fix: Configure AWS credentials (aws configure, env vars, or IAM role)")
    sys.exit(1)

# 2. Bedrock — list Nova models
print("\n[2] Bedrock — Nova Foundation Models")
try:
    bedrock = boto3.client("bedrock", region_name="us-east-1")
    models = bedrock.list_foundation_models(byProvider="Amazon")
    nova = [m for m in models["modelSummaries"] if "nova" in m["modelId"].lower()]
    print(f"    Nova models found: {len(nova)}")
    for m in nova:
        print(f"      • {m['modelId']}  ({m.get('modelName', '')})")
    print("    Status  : ✅ OK")
except Exception as e:
    print(f"    Status  : ❌ FAILED — {e}")

# 3. Nova Lite — Converse API test
print("\n[3] Nova Lite (amazon.nova-lite-v1:0) — Inference Test")
try:
    runtime = boto3.client("bedrock-runtime", region_name="us-east-1")
    response = runtime.converse(
        modelId="amazon.nova-lite-v1:0",
        system=[{"text": "Reply with exactly one word: OPERATIONAL"}],
        messages=[{"role": "user", "content": [{"text": "status check"}]}],
        inferenceConfig={"maxTokens": 10, "temperature": 0.0},
    )
    reply = response["output"]["message"]["content"][0]["text"].strip()
    tokens_in = response["usage"]["inputTokens"]
    tokens_out = response["usage"]["outputTokens"]
    print(f"    Response: {reply}")
    print(f"    Tokens  : {tokens_in} in / {tokens_out} out")
    print("    Status  : ✅ OK — Nova Lite is working")
except Exception as e:
    print(f"    Status  : ❌ FAILED — {e}")

# 4. Nova Multimodal Embeddings test
print("\n[4] Nova Multimodal Embeddings (amazon.nova-embed-multimodal-v1:0)")
try:
    runtime2 = boto3.client("bedrock-runtime", region_name="us-east-1")
    body = json.dumps({
        "inputText": "military radar installation on hilltop",
        "embeddingConfig": {"outputEmbeddingLength": 256},
    })
    resp = runtime2.invoke_model(
        modelId="amazon.nova-embed-multimodal-v1:0",
        body=body,
        contentType="application/json",
        accept="application/json",
    )
    result = json.loads(resp["body"].read())
    embedding = result.get("embedding", [])
    print(f"    Dimensions: {len(embedding)}")
    print(f"    Sample   : [{embedding[0]:.6f}, {embedding[1]:.6f}, ...]")
    print("    Status   : ✅ OK — Embeddings working")
except Exception as e:
    print(f"    Status   : ❌ FAILED — {e}")

# 5. Nova Vision (image analysis) — test with text-only (no image)
print("\n[5] Nova Lite — Vision / Multimodal Capability Check")
try:
    runtime3 = boto3.client("bedrock-runtime", region_name="us-east-1")
    response = runtime3.converse(
        modelId="amazon.nova-lite-v1:0",
        system=[{"text": "You are a military image analyst. Describe what analysis capabilities you have. Reply in 1 sentence."}],
        messages=[{"role": "user", "content": [{"text": "What types of images can you analyze for military intelligence?"}]}],
        inferenceConfig={"maxTokens": 100, "temperature": 0.2},
    )
    reply = response["output"]["message"]["content"][0]["text"].strip()
    print(f"    Response: {reply}")
    print("    Status  : ✅ OK — Vision-capable model responding")
except Exception as e:
    print(f"    Status  : ❌ FAILED — {e}")

print("\n" + "=" * 60)
print("  DIAGNOSTIC COMPLETE")
print("=" * 60)
