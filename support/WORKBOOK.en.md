<!-- generated from WORKBOOK.md sha256:e4eb4a0a1f1fe75155d4e56bee64afe455d8f50e2582a3f38ca1133cb624d3f0 -->

## What it is for and who it is for

The support chat is how to talk to a person at ERPlora without leaving where you work. You write as in any chat, with
images, videos and other files, and the answer appears in the same conversation.

- Each account has **a single conversation**, the same on erplora.com and in all its businesses.
- Each message is also an email: the team gets it in its mailbox and answers with "Reply"; the person gets a copy of
  each answer and can reply from their email.
- The conversation is deleted with the account.
- It is for questions, for help or to ask before buying. To report a failure there is "Report a problem" (ACCOUNTS-F38),
  next to it in the user menu: ERPlora looks into it and answers by email.

Who uses it:

- Any **person with an account** on erplora.com, in the panel and in the businesses they sign in to with that account.
- The **ERPlora team**, from its support mailbox; in the admin it can read a conversation again.

## Reference adopted

- **Help Scout, Crisp and Freshdesk**: a chat for the customer that works on top of email; the team answers by email
  and the answer goes back to the chat.
- **Crisp and Intercom**: one continuous conversation per person, not a new subject every time.

## Before you start

- An erplora.com account is needed. Whoever signs in to a business with a PIN has no account to write with.
- A message takes up to 10,000 characters and 5 files of any type, 20 MB at most all together. A message carries text,
  files or both.
- Each account can send up to 30 messages an hour, counting together those from erplora.com, those from its
  businesses and the reports of "Report a problem".

## Screens

### Support
In the panel, from "Support" in the user menu. The conversation with ERPlora's support takes the whole screen: the
person's messages on the right, support's on the left with the name of whoever answers, the time of each one and the day
above its own; at the top, "See earlier messages" while there are any. At the bottom, "Write a message…", with the clip
("Attach files") and the paper plane ("Send"); what is attached is seen before it is sent and can be removed. It is the
same screen as the hub's.

### Email with an answer
The one the person receives with each answer from the team, in their language, with the name of whoever answers and the
files they sent. When they reply to it, what they write enters the conversation.

### Email with a message
The one the team receives in its mailbox with each message from a customer, in English: what they wrote, their files and,
below, their account, their language, their businesses and where they wrote it from (the panel, the hub or email, with the
business, the screen and the browser). Its subject is always "[Support] " and the account's email, so they all stay in one
thread.

### Admin: Support conversations
erplora.com's admin, only for the ERPlora team and only to be read. A list with the account, the last business it was
written from, the last message and when it started; it is searched by email, name or business. Opening one shows all its
messages, from the oldest to the newest, with the name and size of their files, which are downloaded by pressing their
name.

### Admin: Support messages
The messages of every account, from the newest to the oldest, with the state of their email ("Waiting", "Sent" or "Not
sent") and of the notice to the Hub. Filtering by "Not sent" shows what did not go out and why. One sent without any of
its files says so in its error.

## States of each screen

| State | What the person sees |
|---|---|
| Loading | In Support, "Loading the conversation…"; they can already write. In the admin, the usual loading of a list. |
| Empty | In Support, "How can we help you?" and "Write to us here. A person will answer you in this chat and by email.". In the admin, "0 support conversations" and the empty list. |
| Error | In Support, "The conversation could not be loaded." with the support email and "Try again", and what was already on screen stays; a message that does not leave says why above the box, and what was written and its files stay to be sent again. A message is never kept by halves: neither the text without its files nor the files without their message. |
| No permission | Without a session, "Support" leads to the entrance. The admin does not open without the role; not even a superuser adds, changes or deletes anything. |

## Flows

| ID | Flow | Status |
|---|---|---|
| SUPPORT-F01 | Write to support from erplora.com | done |
| SUPPORT-F02 | Write to support from a business | done |
| SUPPORT-F03 | Go on with the conversation from email | done |
| SUPPORT-F04 | Answer a customer from the support mailbox | done |
| SUPPORT-F05 | Delete the conversation with the account | done |
| SUPPORT-F06 | Read a conversation again in the admin | done |

### SUPPORT-F01 Write to support from erplora.com
Status: done
Actor: any person with an account
Screen: Support (in the panel)
Steps:
1. In the **User menu**, "Support" (also in the account opened from the app): they see the last messages of their conversation, including what they wrote from a business or from their email, and read further back with "See earlier messages". Seeing an answer marks the conversation as read.
2. Writes, attaches files if they want and sends: Enter sends it and Shift+Enter starts a new line; on a touch screen the paper plane ("Send") sends it. The message appears in the conversation at once. With a keyboard and a mouse the cursor stays in the box to write the next one; on a touch screen the keyboard closes and the box stays at the bottom, with the message in view. On Android, attaching first opens a sheet to choose where the file comes from: "Take photo" (only in Chrome), "Photos" or "Device files".
3. The team's answer appears in the same conversation, without reloading, and a copy reaches their email.
4. Photos and videos are seen in the conversation; any other file is downloaded with its name.
In: the text, the files or both.
Out: the message in the account's conversation, with the screen and the browser it was written from, and waiting to go out by email to the team. Event `support.message.added`.
If it fails: with neither text nor files, "Write a message or attach a file."; over the limits, it says which one is exceeded; if a file arrives broken, "A file did not arrive whole. Attach it again."; if the files cannot be kept, "Your files could not be sent. Try again in a moment."; past the messages of an hour, "Too many attempts. Please try again in a few minutes.". In every case nothing of the message is kept. A file that cannot be opened says "The file could not be opened. Try again in a moment." or "That file is no longer in the conversation.". Of a very long email, the conversation shows the beginning; the whole of it is in the email.
Involved: SUPPORT-F04 (the team receives it), accounts (ACCOUNTS-F25, the user menu; ACCOUNTS-F26, the conversation goes in the copy of their data)

### SUPPORT-F02 Write to support from a business
Status: done
Actor: any person who signs in to the business with their erplora.com account
Screen: Support (in the hub)
Steps:
1. Opens "Support" in the hub: sees the same conversation as on erplora.com.
2. Writes, sends and opens the files as in SUPPORT-F01. The business goes with the message.
3. When the team answers, the business they last wrote from tells them.
In: the same as in SUPPORT-F01, plus the business.
Out: the message in the account's conversation, with its business, which becomes the last one it was written from.
If it fails: the same as in SUPPORT-F01. Whoever is no longer in the business neither writes nor reads from it. If the business is deleted, the conversation goes on, without it.
Involved: SUPPORT-F04 (the team receives it), the hub (BASE-F135, its "Support" screen and its notice of an answer)

### SUPPORT-F03 Go on with the conversation from email
Status: done
Actor: any person with an account
Screen: Email with an answer
Steps:
1. Receives the team's answer in their email.
2. Replies to it from their email program, with files if they want.
3. Within a minute, what they wrote enters the conversation, without the quoted text or the signature, and reaches the team like what is written in the chat.
In: the email they reply with, from their address or from another one of theirs.
Out: the message in the conversation, written from email.
If it fails: an empty email, an automatic reply (a holiday notice), a returned email and one that does not answer the conversation do not enter. The chat's limits do not count here: the cap is the email's own; of one over 45 MB its text enters, and says which files did not arrive.
Involved: SUPPORT-F04 (the team receives it)

### SUPPORT-F04 Answer a customer from the support mailbox
Status: done
Actor: ERPlora team
Screen: Email with a message, in the team's email program
Steps:
1. Each message from a customer reaches the support mailbox, with one thread per conversation.
2. Answers with "Reply", with files if needed.
3. Within a minute, the answer enters the conversation with the name of whoever answers, without the quoted text or the signature.
4. The customer gets a copy in their email and, if they wrote from a business, is told there.
In: the email they answer with.
Out: the answer in the conversation, in the customer's email and in the notice to the last business they wrote from. Event `support.message.added`.
If it fails: the same email read twice enters only once; an empty one does not enter. An email that cannot go out is tried again for a day and its state is seen in the admin (SUPPORT-F06). A file the store does not open does not hold the message: after a few minutes of retries, the email goes out with the text and the other files and says the name and size of the missing one; it gives the team the address of the conversation in the admin, where it is downloaded, and tells the person they have it in the chat. One that cannot be read stays flagged in the chat's mailbox for a person to look at. While the chat has no mailbox of its own, the customer's message reaches the team all the same, and "Reply" writes straight to their email, outside the conversation.
Involved: SUPPORT-F01, SUPPORT-F02 and SUPPORT-F03 (the person sees it)

### SUPPORT-F05 Delete the conversation with the account
Status: done
Actor: system
Screen: Account › Profile
Steps:
1. An account is deleted: by its owner (ACCOUNTS-F27) or by erplora.com after years unused.
2. Its conversation, the messages of both sides and all their files go with it.
In: the account being deleted.
Out: no conversation, messages or files of that account on erplora.com; everyone else's, untouched.
If it fails: if the account is not deleted in the end, the conversation and the files stay. If the file store does not answer, the account is deleted all the same and the failure is logged with the folder to delete.
Involved: accounts (ACCOUNTS-F27, deleting the account)

### SUPPORT-F06 Read a conversation again in the admin
Status: done
Actor: ERPlora team
Screen: Admin: Support conversations, Admin: Support messages
Steps:
1. Enters erplora.com's admin and opens "Support conversations".
2. Searches for the account by its email, its name or its business and opens its conversation.
3. Reads the messages of both sides, with the name and size of their files, where each one was written from and whether its email went out. Pressing a file downloads it.
4. In "Support messages", filters by "Not sent" to see what did not go out and the reason.
In: the team's account with its role (superuser or support group).
Out: nothing: it is only read.
If it fails: without the role, the admin does not open nor gives a file; if the store does not open one at that moment, it says so; nobody adds, changes or deletes a message.
Involved: none
