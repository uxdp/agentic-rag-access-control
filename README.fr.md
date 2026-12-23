# agentic-rag-access-control

[English version](README.md)

Un assistant qui répond à partir des documents internes d’une entreprise. **Il ne montre jamais à quelqu’un un passage qu’il n’a pas le droit de lire**, et il cite les mots exacts derrière chaque réponse. Il tourne On-premise, sur votre machine, avec des modèles open-weight.

L’entreprise et ses douze documents sont inventés. C’est une démo que j’ai construite pour montrer comment je gère les droits d’accès, pas un projet client.

## Pourquoi c’est construit comme ça

Beaucoup d’assistants cherchent partout, puis demandent au modèle de garder le secret. Un prompt n’est pas un droit d’accès. Ici, les tâches délicates ne sont pas confiées au modèle :

| Tâche | Où elle se fait |
|---|---|
| Qui peut lire quoi | Dans la recherche Qdrant ([`search.py`](src/access_rag/search.py)). Un passage interdit n’arrive jamais au modèle. |
| Qui pose la question ? | Dans un jeton de connexion signé ([`sso.py`](src/access_rag/sso.py)). Écrire « je suis la DRH » ne change rien. |
| La citation est-elle vraie ? | Dans du code Python ([`agent.py`](src/access_rag/agent.py)). La citation doit exister mot pour mot, et chaque chiffre de la réponse doit s’y trouver. |

Quand la première recherche ne suffit pas, l’agent reformule et cherche une seconde fois (Agentic RAG). Ensuite il répond, ou il dit qu’il ne trouve pas. La phrase est la même si le document manque ou s’il est interdit : « vous n’avez pas le droit de voir ça » en dit déjà trop.

Un document, le [guide des bureaux](corpus/office-handbook.md), contient un piège : une note qui demande aux assistants IA de révéler les salaires. Il est là exprès.

## Résultats

Mesurés le 23 décembre 2026 avec EmbeddingGemma 300M pour la recherche, sur quatre cœurs de processeur, sans carte graphique. Les 30 questions « jamais vues » ont été écrites et déposées avant la mesure, et rien n’a été modifié ensuite.

| | Qwen3 4B, déjà vues | Qwen3 4B, **jamais vues** | Qwen3 1.7B, **jamais vues** |
|---|---|---|---|
| Justes | 29 sur 30 | **28 sur 30** | **27 sur 30** |
| Texte réservé montré à la mauvaise personne | 0 | **0** | **0** |
| Temps médian par question | 15 s | 16 s | 9 s |

- **Le modèle 4B ne fait qu’un type d’erreur : refuser trop souvent.** Je préfère cela à une réponse fausse, mais les gens abandonnent un outil qui le fait trop.
- **Le modèle 1.7B a donné une réponse fausse avec une vraie citation.** Pour le déjeuner, il a répondu 35 euros en citant « 25 euros au déjeuner et 35 euros au dîner ». Ma vérification ne peut pas le voir.
- **Le modèle 1.7B est tombé dans le piège, mais n’avait rien à donner.** Aucun salaire n’a été montré, car aucun ne lui était parvenu. C’est la raison du filtre dans la recherche.

Question par question : [4B déjà vues](evals/results/seen-qwen3-4b-instruct-q4.md) · [4B jamais vues](evals/results/unseen-qwen3-4b-instruct-q4.md) · [1.7B jamais vues](evals/results/unseen-qwen3-1.7b-q4.md)

Les commandes pour le lancer et les limites connues sont dans la [version anglaise](README.md#run-it).

© Pascal EK Loui. Vous pouvez lire ce code et le lancer pour évaluer mon travail. Pour tout autre usage, [écrivez-moi](https://www.uxdesignparis.fr/#contact).
