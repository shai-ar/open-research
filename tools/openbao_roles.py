"""Generate deny-by-default OpenBao policy and JWT role templates; no live credentials."""
import json
from pathlib import Path
PROJECTS = ["open-research","engineering-portfolio","engineering-intelligence-lab","ai-engineering-research-lab","appsec-engineering-lab","devsecops-platform","api-security-engineering","llm-security-platform","vulnerability-management","secure-travel-architecture"]
def configuration(name):
    if name not in PROJECTS:
        raise ValueError("unknown repository")
    policy = 'path "kv/data/projects/'+name+'/runtime" { capabilities = ["read"] }\n'
    role = {"role_type":"jwt","user_claim":"repository_id","bound_audiences":["openbao-engineering"],"bound_claims":{"repository":"shai-ar/"+name,"ref":"refs/heads/main","event_name":"workflow_dispatch","environment":"vault-approved"},"token_policies":[name],"token_no_default_policy":True,"token_ttl":"5m","token_explicit_max_ttl":"5m"}
    return policy,role
if __name__ == "__main__":
    for name in PROJECTS:
        policy,role=configuration(name)
        print(json.dumps({"repository":name,"policy":policy,"role":role}))
