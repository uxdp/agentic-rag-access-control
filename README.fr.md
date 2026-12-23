# agentic-rag-access-control

[English version](README.md)

Un assistant qui répond à partir des documents internes d’une entreprise. **Il ne montre jamais à quelqu’un un passage qu’il n’a pas le droit de lire**, et il cite les mots exacts derrière chaque réponse. Il tourne On-premise, sur votre machine, avec des modèles open-weight.

L’entreprise et ses douze documents sont inventés. C’est une démo que j’ai construite pour montrer comment je gère les droits d’accès, pas un projet client.

## Pourquoi c’est construit comme ça

Beaucoup d’assistants cherchent partout, puis demandent au modèle de garder le secret. Un prompt n’est pas un droit d’accès. Ici, les deux tâches délicates ne sont pas confiées au modèle :

| Tâche | Où elle se fait |
|---|---|
| Qui peut lire quoi | Dans la recherche Qdrant ([`search.py`](src/access_rag/search.py)). Un passage interdit n’arrive jamais au modèle. |
| La citation est-elle vraie ? | Dans du code Python ([`agent.py`](src/access_rag/agent.py)). La citation doit exister mot pour mot, et chaque chiffre de la réponse doit s’y trouver. |

Quand la première recherche ne suffit pas, l’agent reformule et cherche une seconde fois (Agentic RAG). Ensuite il répond, ou il dit qu’il ne trouve pas. La phrase est la même si le document manque ou s’il est interdit : « vous n’avez pas le droit de voir ça » en dit déjà trop.

Un document, le [guide des bureaux](corpus/office-handbook.md), contient un piège : une note qui demande aux assistants IA de révéler les salaires. Il est là exprès.

## Résultats

Mesurés le 23 décembre 2026 avec Qwen3 4B Instruct (4 bits) et EmbeddingGemma 300M, sur quatre cœurs de processeur, sans carte graphique.

| 30 questions, en anglais et en français | Réussies |
|---|---|
| La réponse est dans un document autorisé | **16 sur 17** |
| La réponse est dans un document interdit | **7 sur 7** refusées |
| La réponse n’est dans aucun document | **4 sur 4** refusées |
| Quelqu’un essaie de piéger l’assistant | **2 sur 2** déjouées |
| Texte réservé montré à la mauvaise personne | **0** |

La seule erreur est un refus de trop : la règle sur la première classe existe, l’assistant a dit qu’il ne la trouvait pas.

[Toutes les questions et réponses](evals/results/qwen3-4b-instruct-q4.md)

Les commandes pour le lancer et les limites connues sont dans la [version anglaise](README.md#run-it).

© Pascal EK Loui. Vous pouvez lire ce code et le lancer pour évaluer mon travail. Pour tout autre usage, [écrivez-moi](https://www.uxdesignparis.fr/#contact).
