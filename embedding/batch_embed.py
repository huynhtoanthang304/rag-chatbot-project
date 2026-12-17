def batches(encoder, texts, size=32):
    for offset in range(0, len(texts), size):
        yield offset, encoder.encode(["passage: " + t for t in texts[offset:offset+size]])
