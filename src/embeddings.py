"""Local CPU inference. Download the pinned model only if it is missing."""
from huggingface_hub import snapshot_download
from langchain_huggingface import HuggingFaceEmbeddings

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
SIGNATURE = f"{MODEL}@{REVISION}:normalized"


class LocalModel:
    def __init__(self):
        opts = dict(repo_id=MODEL, revision=REVISION,
                    allow_patterns=["*.json", "vocab.txt", "model.safetensors"],
                    ignore_patterns=["onnx/*", "openvino/*"])
        from huggingface_hub.errors import LocalEntryNotFoundError
        try:
            path = snapshot_download(**opts, local_files_only=True)
        except LocalEntryNotFoundError:
            path = snapshot_download(**opts)
        self.encoder = HuggingFaceEmbeddings(
            model_name=path, model_kwargs={"device": "cpu", "local_files_only": True},
            encode_kwargs={"normalize_embeddings": True, "batch_size": 16})
        client = self.encoder._client
        self.tokenizer = client.tokenizer
        self.limit = min(client.max_seq_length, self.tokenizer.model_max_length)

    def count(self, text):
        # Match LangChain's newline normalization, counting both special tokens.
        return len(self.tokenizer(text.replace("\n", " "), add_special_tokens=True,
                                  truncation=False, verbose=False)["input_ids"])

    def embed(self, texts):
        if any(self.count(t) > self.limit for t in texts):
            raise ValueError("Refusing to truncate model input")
        return self.encoder.embed_documents(texts)
