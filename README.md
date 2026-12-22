# bip-ipsec-viewer

Application web locale pour afficher le résultat JSON d’une requête HTTP exécutée sur `kamelia` via SSH. `kamelia` interroge ensuite le BIP à l’adresse IP choisie.

## Fonctionnement

1. L’utilisateur choisit l’IP LAN et la version de l’API dans le navigateur.
2. Le serveur local construit la commande curl et l’exécute via SSH sur `kamelia`.
3. `kamelia` interroge le BIP avec les certificats indiqués.
4. Le JSON retourné est affiché dans la page.

## Prérequis

- Python 3.6 ou plus récent (Python 3.8 ou plus récent recommandé)
- client OpenSSH
- clé SSH `~/.ssh/dominique_private_key.dat` et accès à `kamelia`
- certificats présents sur `kamelia` aux chemins indiqués dans `app.py`

Vérifiez une première fois la connexion SSH depuis un terminal afin de valider l’empreinte de l’hôte et de débloquer la clé si nécessaire.

## Lancement

```bash
python3 app.py
```

Ouvrez [l’application locale](http://127.0.0.1:8000), choisissez l’IP LAN et la version de l’API, puis cliquez sur **Exécuter**.

Pour utiliser un autre port :

```bash
PORT=8080 python3 app.py
```

## Configuration

L’interface impose le préfixe `192.168.` et utilise par défaut l’IP `192.168.1.1`. La version d’API par défaut est `1.0` si le troisième octet vaut `1`, et `2.0` s’il vaut `2`, `3` ou `4`. Pour les autres valeurs du troisième octet, choisissez manuellement `1.0` ou `2.0`.

Les paramètres SSH et les options curl sont dans `app.py`. L’argument `body.ipv4.address` n’est pas utilisé, car `curl` l’interprétait comme un second hôte.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Sécurité

Le serveur écoute uniquement sur `127.0.0.1`. L’IP doit commencer par `192.168.` avec quatre octets valides, et la version d’API doit être `1.0` ou `2.0`. La clé privée reste sur votre machine et n’est pas incluse dans le dépôt.
