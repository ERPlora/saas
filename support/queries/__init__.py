"""Reads of support: an account's conversation, its files and what «Download my data» takes of it.

One module per entity or use case. Nothing is re-exported here: a name is imported from its own module
(``from support.queries.conversations import message_list``).
"""

# Importing a module registers its operations; the ``as`` tells ruff the import is kept on purpose.
from support.queries import conversations as conversations
