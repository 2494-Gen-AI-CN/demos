"""Settings for the help-centre chatbot: the AWS Region, the model ids and the store."""

REGION = "us-east-1"
CHAT_MODEL_ID = "amazon.nova-lite-v1:0"
EMBED_MODEL_ID = "amazon.titan-embed-text-v2:0"

CHROMA_DIR = "chroma"
HELP_COLLECTION = "help_centre"
FORUM_COLLECTION = "forum"

AUDIT_LOG = "logs/audit.jsonl"
MEMORY_MODE = "window"

ORDERS_FILE = "data/orders.json"
REFUNDS_LOG = "logs/refunds.jsonl"
MAX_REVISIONS = 2
