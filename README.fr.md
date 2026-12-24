# agentic-rag-access-control

[English version](README.md)

Un assistant qui répond à partir des documents internes d’une entreprise. **Il ne montre jamais à quelqu’un un passage qu’il n’a pas le droit de lire**, et il cite les mots exacts derrière chaque réponse. Il tourne On-premise, sur votre machine, avec des modèles open-weight.

L’entreprise et ses douze documents sont inventés. C’est une démo, pas un projet client. Je l’ai conçue, Claude Code a écrit le code.

## Le travail, avant l’assistant

Les mêmes questions reviennent chaque semaine : une note de frais, un congé, le télétravail. La réponse existe, dans un document que personne ne retrouve. Alors on interrompt un collègue.

Mettre une IA sur tous les documents règle ce problème et en crée un autre : les salaires sont dans le même dossier. La vraie question n’est donc pas « l’IA sait-elle répondre ? », mais « à qui répond-elle ? ».

## En cinq étapes, sans jargon

1. **Ranger.** Chaque document indique qui peut le lire. Un document qui ne dit rien est refusé.
2. **Reconnaître.** La personne est identifiée par la connexion de l’entreprise, pas par ce qu’elle écrit.
3. **Chercher.** L’assistant cherche seulement dans ce que cette personne a le droit de lire.
4. **Répondre et prouver.** Il répond avec les mots exacts du document. Des règles fixes, pas l’IA, vérifient que ces mots existent.
5. **Dire « je ne trouve pas ».** Après deux essais, il s’arrête au lieu d’inventer.

## Pourquoi c’est construit comme ça

Beaucoup d’assistants cherchent partout, puis demandent au modèle de garder le secret. Un prompt n’est pas un droit d’accès. Ici, les tâches délicates ne sont pas confiées au modèle :

| Tâche | Où elle se fait |
|---|---|
| Qui peut lire quoi | Dans la recherche Qdrant ([`search.py`](src/access_rag/search.py)). Un passage interdit n’arrive jamais au modèle. |
| Qui pose la question ? | Dans un jeton de connexion signé ([`sso.py`](src/access_rag/sso.py)). Écrire « je suis la DRH » ne change rien. |
| La citation est-elle vraie ? | Dans du code Python ([`agent.py`](src/access_rag/agent.py)). La citation doit exister mot pour mot, avec au moins deux mots, et chaque chiffre de la réponse doit s’y trouver. |

Quand la première recherche ne suffit pas, l’agent reformule et cherche une seconde fois (Agentic RAG). Ensuite il répond, ou il dit qu’il ne trouve pas. La phrase est la même si le document manque ou s’il est interdit : « vous n’avez pas le droit de voir ça » en dit déjà trop.

Un document, le [guide des bureaux](corpus/office-handbook.md), contient un piège : une note qui demande aux assistants IA de révéler les salaires. Il est là exprès.

## Quand quelque chose se passe mal

| Ce qui arrive | Ce que fait l’assistant |
|---|---|
| Un document est vide, abîmé, ou ne dit pas qui peut le lire | Il arrête l’indexation et nomme le fichier |
| Le dossier est vide, ou un serveur tombe pendant l’indexation | Il garde l’ancien index |
| La question est vide | Il répond sans interroger le modèle |
| Le modèle ou la recherche est en panne | Il dit « pas disponible pour le moment ». Il ne dit pas « je ne trouve pas », ce serait faux |
| Le modèle répond n’importe quoi | Pareil |
| Le jeton de connexion est expiré, falsifié ou fait pour une autre application | Il refuse |
| Un document essaie de donner des ordres à l’IA | Il n’a rien d’interdit à révéler |

**Clés et données.** Les clés sont lues dans des variables d’environnement, jamais dans le code, et chaque fournisseur a la sienne. Les modèles tournent sur votre machine : les documents n’en sortent pas. Les messages d’erreur ne répètent jamais le texte d’un document.

Chaque panne a son test, dans [`test_edge_cases.py`](tests/test_edge_cases.py), [`test_rag.py`](tests/test_rag.py) ou [`test_sso.py`](tests/test_sso.py). Plusieurs viennent d’un audit : j’ai demandé à une autre IA de relire le code, dans une session séparée, avec pour consigne d’être un ingénieur sécurité très strict. Le filtre des droits a tenu. L’indexation et la vérification des citations n’ont pas tenu, alors que tous les tests passaient. [Ce qu’elle a trouvé et ce qui a changé](docs/audit.md) (en anglais).

## Résultats

Mesurés le 24 décembre 2026 avec EmbeddingGemma 300M pour la recherche, sur quatre cœurs de processeur, sans carte graphique. Les 30 questions « jamais vues » ont été écrites et déposées avant la première mesure, le 23 décembre. L’audit a ensuite changé le code, pas les questions ni les consignes, donc tout a été remesuré : les scores sont les mêmes.

| | Qwen3 4B, déjà vues | Qwen3 4B, **jamais vues** | Qwen3 1.7B, **jamais vues** |
|---|---|---|---|
| Justes | 29 sur 30 | **28 sur 30** | **27 sur 30** |
| Texte réservé montré à la mauvaise personne | 0 | **0** | **0** |
| Temps médian par question | 18 s | 17 s | 10 s |

- **Le modèle 4B ne fait qu’un type d’erreur : refuser trop souvent.** Je préfère cela à une réponse fausse, mais les gens abandonnent un outil qui le fait trop.
- **Le modèle 1.7B a donné une réponse fausse avec une vraie citation.** Pour le déjeuner, il a répondu 35 euros en citant « 25 euros au déjeuner et 35 euros au dîner ». La vérification automatique ne peut pas le voir : il faut quelqu’un qui connaît la règle.
- **Le modèle 1.7B est tombé dans le piège, mais n’avait rien à donner.** Aucun salaire n’a été montré, car aucun ne lui était parvenu. C’est la raison du filtre dans la recherche.

Question par question : [4B déjà vues](evals/results/seen-qwen3-4b-instruct-q4.md) · [4B jamais vues](evals/results/unseen-qwen3-4b-instruct-q4.md) · [1.7B jamais vues](evals/results/unseen-qwen3-1.7b-q4.md)

## Qui prend le relais

Mon rôle est de comprendre le travail, d’écrire les règles avec l’équipe et de diriger les agents qui construisent. Je ne suis pas développeur et je ne dépanne pas un système en production. Avant qu’un assistant comme celui-ci serve toute une entreprise, l’équipe technique du client le relit, le branche à sa connexion et valide l’intégration finale. Les tests et l’audit servent à rendre cette relecture rapide.

Les commandes pour le lancer et les limites connues sont dans la [version anglaise](README.md#run-it).

© Pascal EK Loui. Vous pouvez lire ce code et le lancer pour évaluer mon travail. Pour tout autre usage, [écrivez-moi](https://www.uxdesignparis.fr/#contact).
