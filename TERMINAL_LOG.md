# TERMINAL_LOG.md

Output of `kubectl -n haven describe pod -l app=photo-api` before and after fixing `k8s/`, plus verification of the running Service.

## Before fixes

Run against the unedited `k8s/` manifests on `kind` (probes pointed to `/health`, Service `targetPort` was `8081`, and no RBAC existed for `ConfigMap` `haven-config`, leaving the pod unready):

```bash
kubectl -n haven describe pod -l app=photo-api
```

```text
Name:             photo-api-65dc54d946-zlrr2
Namespace:        haven
Priority:         0
Service Account:  photo-api
Node:             haven-control-plane/172.18.0.2
Start Time:       Sat, 12 Dec 2026 21:59:56 +0000
Labels:           app=photo-api
                  pod-template-hash=65dc54d946
Annotations:      <none>
Status:           Running
IP:               10.244.0.6
IPs:
  IP:           10.244.0.6
Controlled By:    ReplicaSet/photo-api-65dc54d946
Containers:
  photo-api:
    Container ID:   containerd://d2e33bc48467bf74be4aaa00ca894185d7a15cf3a44819ce7c2e5eb7b31006d9
    Image:          haven/photo-api:dev
    Image ID:       sha256:4eda1096ab641863052ee97c61be74b5903f037654a2987673b7ae2e0bfad785
    Port:           8080/TCP
    Host Port:      0/TCP
    State:          Running
      Started:      Sat, 12 Dec 2026 21:59:57 +0000
    Ready:          False
    Restart Count:  0
    Liveness:       http-get http://:8080/health delay=5s timeout=1s period=5s successThreshold=1 failureThreshold=3
    Readiness:      http-get http://:8080/health delay=0s timeout=1s period=5s successThreshold=1 failureThreshold=3
    Environment:    <none>
    Mounts:
      /var/run/secrets/kubernetes.io/serviceaccount from kube-api-access-7bl76 (ro)
Conditions:
  Type                        Status
  PodReadyToStartContainers   True
  Initialized                 True
  Ready                       False
  ContainersReady             False
  PodScheduled                True
Volumes:
  kube-api-access-7bl76:
    Type:                    Projected (a volume that contains injected data from multiple sources)
    TokenExpirationSeconds:  3607
    ConfigMapName:           kube-root-ca.crt
    Optional:                false
    DownwardAPI:             true
QoS Class:                   BestEffort
Node-Selectors:              <none>
Tolerations:                 node.kubernetes.io/not-ready:NoExecute op=Exists for 300s
                             node.kubernetes.io/unreachable:NoExecute op=Exists for 300s
```

## After fixes

Run after fixing probes (`/healthz` liveness, `/ready` readiness), Service `targetPort` (`8080`), and adding least-privilege RBAC (`k8s/rbac.yaml`):

```bash
kubectl -n haven describe pod -l app=photo-api
```

```text
Name:             photo-api-7874d6797b-v82zs
Namespace:        haven
Priority:         0
Service Account:  photo-api
Node:             haven-control-plane/172.18.0.2
Start Time:       Sat, 12 Dec 2026 22:18:45 +0000
Labels:           app=photo-api
                  pod-template-hash=7874d6797b
Annotations:      kubectl.kubernetes.io/restartedAt: 2026-12-12T22:18:45Z
Status:           Running
IP:               10.244.0.7
IPs:
  IP:           10.244.0.7
Controlled By:    ReplicaSet/photo-api-7874d6797b
Containers:
  photo-api:
    Container ID:   containerd://18c8266578abcf8999c78784370eff398f31d3e9fe65d1886979274f273493d1
    Image:          haven/photo-api:dev
    Image ID:       sha256:4eda1096ab641863052ee97c61be74b5903f037654a2987673b7ae2e0bfad785
    Port:           8080/TCP
    Host Port:      0/TCP
    State:          Running
      Started:      Sat, 12 Dec 2026 22:18:46 +0000
    Ready:          True
    Restart Count:  0
    Liveness:       http-get http://:8080/healthz delay=5s timeout=1s period=5s successThreshold=1 failureThreshold=3
    Readiness:      http-get http://:8080/ready delay=0s timeout=1s period=5s successThreshold=1 failureThreshold=3
    Environment:    <none>
    Mounts:
      /var/run/secrets/kubernetes.io/serviceaccount from kube-api-access-ptrjg (ro)
Conditions:
  Type                        Status
  PodReadyToStartContainers   True
  Initialized                 True
  Ready                       True
  ContainersReady             True
  PodScheduled                True
Volumes:
  kube-api-access-ptrjg:
    Type:                    Projected (a volume that contains injected data from multiple sources)
    TokenExpirationSeconds:  3607
    ConfigMapName:           kube-root-ca.crt
    Optional:                false
    DownwardAPI:             true
QoS Class:                   BestEffort
Node-Selectors:              <none>
Tolerations:                 node.kubernetes.io/not-ready:NoExecute op=Exists for 300s
                             node.kubernetes.io/unreachable:NoExecute op=Exists for 300s
```

## Service verification (`./scripts/verify_b0.sh`)

```text
deployment "photo-api" successfully rolled out
{"service": "photo-api", "config": {"max_upload_mb": "25", "region": "us-east-1"}}
B0 OK (restarts: 0)
```
