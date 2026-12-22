# bip-ipsec-viewer

Application web locale pour afficher le résultat JSON d’une requête HTTP exécutée sur `kamelia` via SSH. `kamelia` interroge ensuite le BIP à l’adresse `192.168.1.198`.

## Fonctionnement

1. Le navigateur appelle le serveur local.
2. Le serveur exécute via SSH la commande curl fixe sur `kamelia`.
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

Ouvrez [l’application locale](http://127.0.0.1:8000).

Pour utiliser un autre port :

```bash
PORT=8080 python3 app.py
```

## Configuration

Les paramètres SSH et les arguments curl sont dans `app.py`. La commande distante reprend les arguments fournis, y compris le dernier argument `body.ipv4.address`. Si cet argument est un filtre JSON et non une URL supplémentaire, retirez-le de `CURL_ARGS`.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Sécurité

Le serveur écoute uniquement sur `127.0.0.1`. Il n’exécute pas de commande arbitraire : la commande SSH/curl est fixe. La clé privée reste sur votre machine et n’est pas incluse dans le dépôt.
