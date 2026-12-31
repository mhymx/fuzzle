"""AirLLM ranking service. One CPU layer at a time, no remote code, loopback only."""
import os, sys, json, time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
MODEL="SmolLM2-135M-Instruct"
ROOT=Path(sys.argv[1]) if __name__=="__main__" else Path(".")
def rank(prompt):
    # Constrain generation to a single valid option token. The title is an extract.
    start=time.monotonic()
    options=json.loads(prompt.rsplit("\nCandidates ",1)[-1])[:10]
    q=prompt.split("\nCandidates ")[0][:200]+"\n"+"\n".join(str(i)+". "+o["quote"][:95] for i,o in enumerate(options))
    q+="\nAnswer with the single best option number."
    ids=tokenizer.apply_chat_template([{"role":"user","content":q}],add_generation_prompt=True,return_tensors="pt")[:,:511]
    with torch.inference_mode():
        logits=net.forward(input_ids=ids,use_cache=False,return_dict=True).logits[0,-1]
    ids=[tokenizer.encode(str(i),add_special_tokens=False)[-1] for i in range(len(options))]
    scores=logits[ids].softmax(dim=0)
    i=int(scores.argmax())
    return {"choices":[{"message":{"role":"assistant","content":json.dumps(dict(id=i))}}],
       "model":MODEL,"timings":{"predicted_per_second":1/(time.monotonic()-start),"confidence":round(float(scores[i]),4)}}
class Handler(BaseHTTPRequestHandler):
    def send(self,x,status=200):
        data=json.dumps(x).encode()
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        if self.path!="/v1/models":return self.send({},404)
        self.send({"data":[{"id":MODEL,"object":"model","owned_by":"airllm-local"}]})
    def do_POST(self):
        if self.path!="/v1/chat/completions":return self.send({},404)
        if self.headers.get('Origin') or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send({},403)
        try:
            n=int(self.headers['Content-Length'])
            if not 0<n<=64000:raise ValueError("Request size")
            obj=json.loads(self.rfile.read(n))
            if obj["model"]!=MODEL:raise ValueError("Choose installed AirLLM weights")
            self.send(rank(obj["messages"][-1]["content"]))
        except Exception as exc:
            print(type(exc).__name__,str(exc)[:160],flush=True)
            self.send({"error":"Expected a Fuzzle ranking request"},422)
if __name__=="__main__":
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HOME=str(ROOT.parent/"cache"),HF_HUB_DISABLE_TELEMETRY="1",TOKENIZERS_PARALLELISM="false")
    with HTTPServer(("127.0.0.1",int(sys.argv[2])),Handler) as server:
        import torch,airllm
        from transformers import AutoTokenizer
        torch.set_num_threads(3)
        tokenizer=AutoTokenizer.from_pretrained(str(ROOT),local_files_only=True)
        net=airllm.AirLLMLlama2(str(ROOT),device="cpu",dtype=torch.float32,prefetching=False,max_seq_len=512)
        print("AirLLM ready",flush=True)
        server.serve_forever()
