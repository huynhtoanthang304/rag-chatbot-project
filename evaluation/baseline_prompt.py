def request_payload(question, source, model):
    return {"model": model, "stream": False, "options": {"temperature": 0, "num_predict": 180},
               "format": {"type": "object", "properties": {"answer": {"type": "string"}},
                          "required": ["answer"]},
               "messages": [{"role": "system", "content": (
                   "Answer the question in Vietnamese using only the supplied passage. "
                   "Copy sentences containing conditions or time constraints verbatim. "
                   "Preserve all amounts, dates, numbers and the order of actions. "
                   "Put the Vietnamese answer in the JSON field answer.")},
                   {"role": "user", "content": f"Question: {question}\nPassage: {source}"}]}
