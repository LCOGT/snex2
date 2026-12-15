# ingress-local-lco-earth

## Description

This package provides a bare-bones [`networking.k8s.io/v1.Ingress`](https://kubernetes.io/docs/concepts/services-networking/ingress/)
that you can use to expose services at addresses like `https://something-something.local.lco.earth` that are accesible locally from
your browser.

This works using a wildcard DNS record, `*.local.lco.earth`, that points to `127.0.0.1`.
This also means that an Ingress Controller must be running and exposed on host port 80 & 433 on the local cluster for this to work.
In addtion, if you want valid TLS termination you should point the Ingress Controller to this [TLS cert](https://github.com/LCOGT/local-lco-earth-cert/blob/main/tls.yaml). It's updated periodically, so you should also take that into account.

This is all done for you if you use the cluster setup by https://github.com/LCOGT/devenv-k8s. i.e. using `devenv-k8s-cluster-up`


## Usage

Clone this package:

```shell
kpt pkg get https://github.com/LCOGT/kpt-pkg-catalog/ingress-local-lco-earth ing-myname
```

Customize `ing.yaml`

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: example
spec:
  ingressClassName: "nginx"
  rules:
    - host: "something-something.local.lco.earth" # This has to end in `local.lco.earth` and can only be one subdomain deep if you want TLS termination.
      http:
      ...
...
```

And then render to update resources:

```shell
kpt fn render
```

This package is also a Kustomization, so it can also be referenced by other
Kustomizations:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ./ing-myname/
```
