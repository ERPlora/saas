"""Reads of support: what waits for the ``saas-worker`` and the threads of mails of each side.

One module per entity or use case. Nothing is re-exported here: a name is imported from its own module
(``from support.queries.mail_threads import answered``).
"""

# Importing a module registers its operations; the ``as`` tells ruff the import is kept on purpose.
from support.queries import mail_queue as mail_queue
from support.queries import mail_threads as mail_threads
