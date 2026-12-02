"""Writes of support: the messages of either side and the files that go with them.

One module per entity or use case. Nothing is re-exported here: a name is imported from its own module
(``from support.services.messages import add_customer_message``). A module logs as ``support.services``.
"""

# Importing a module registers its operations; the ``as`` tells ruff the import is kept on purpose.
from support.services import stored_files as stored_files
from support.services import messages as messages
from support.services import conversation as conversation
from support.services import mail_queue as mail_queue
