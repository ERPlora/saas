<!-- generated from WORKBOOK.md sha256:77984c2812fe2fd68a471fd2c8b05e4953086b48fbee103b98fcc54c8771e06b -->

## What it is for and who uses it

The Hub never talks to the provider of an AI model: it talks to erplora.com, which has the provider's key, decides
which model answers and calls it. So the key never leaves erplora.com and the AI spend is controlled in one place.

- Each provider's key lives only in the secret of erplora.com's environment, never in the database nor in the admin: a
  provider with its key answers, one without it does not, and the admin says which one has it without showing any of it.
- One model answers and, if its provider fails, a fallback one.
- Before a model answers it can be tried from the admin, with how long it takes, what it consumes and what it costs.
- Each message a person writes to the assistant spends one of the monthly allowance of their business's plan (a demo
  has 10 in its whole life); the rest (the tools and the attachments) spends no messages, but is measured;
  searching the documentation spends nothing.
- erplora.com uses the conversation to call the model and forgets it: it keeps it nowhere.

Who uses it:

- **ERPlora's staff**, in erplora.com's admin, with the AI gateway's permissions. The support group does not have
  them: the keys are ERPlora's spend.
- The **Hub's assistant** of each business (and of each demo): it sends erplora.com each turn, its attachments, the
  questions about how something is done in ERPlora (ASSISTANT-F28), and shows the person what is
  left of the allowance.
- **ERPlora's staff**, in "Assistant usage records", see what each business spends with each model and what it costs.
- The **person with an account** at erplora.com, in the panel: opens the assistant with the "Assistant" button of the
  bar and asks it about their businesses, what they pay and their account
  (ASSISTANT-F25), with 30 messages a month (ASSISTANT-F26).

## Adopted reference

- **AI gateways** (OpenRouter, Portkey, Cloudflare AI Gateway, Vercel AI Gateway, LiteLLM's router): a primary model
  and a fallback one if the provider fails; the providers' keys in the gateway, never in the client.
- **Keys in the environment** (Twelve-Factor's configuration, https://12factor.net/config; LiteLLM's proxy,
  https://docs.litellm.ai/docs/proxy/configs; the SDKs of OpenAI, Anthropic and Alibaba's DashScope, which read
  `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` and `DASHSCOPE_API_KEY`): the key is in the secrets manager and the application
  reads it from the environment when it starts; it is not copied to the database nor typed in a panel.
- **The providers' consoles** (OpenAI, Anthropic, Google AI Studio, DeepSeek): the key is created and rotated in the
  provider's console; the list of models comes from the provider's own API
  (https://platform.openai.com/docs/models, https://docs.anthropic.com/en/docs/about-claude/models).
- **Assistants with an allowance** (ChatGPT, Claude, Gemini, Microsoft 365 Copilot, Shopify Magic): a number of
  messages per period by plan, which comes back when the next one starts; when it is spent the person is told and a
  plan up is offered; a message that fails before answering is not charged. The tools that are not the business's
  are run by the server, never by the device. To speak, the microphone of the device's keyboard writes in the box as in
  any field: erplora.com only receives text.
- **Email notices of an allowance** (ASSISTANT-F29): one email on nearing the limit and another on reaching it, also in the
  products that already show it on screen. GitHub, at 90 % and 100 % of what the plan includes
  (https://docs.github.com/en/billing/concepts/budgets-and-alerts); HubSpot, at 75 % and 100 % of its monthly AI limit
  (https://knowledge.hubspot.com/records/understand-communication-analysis-limit-notifications); Tern, at 75, 90 and
  100 % of its AI allowance per person (https://help.tern.travel/en/articles/15303956-ai-usage-limits); Eraser
  (https://docs.eraser.io/docs/usage-based-pricing) and Outfunnel
  (https://support.outfunnel.com/en/articles/3245437-what-happens-if-i-exceed-my-monthly-active-contacts-plan-limit),
  at 80 % and 100 %; Vercel, "Usage increased" and "Usage limit reached" (https://vercel.com/docs/notifications);
  Userflow, at 90 % and on stopping at the limit
  (https://help.userflow.com/docs/managing-the-ai-assistant-usage-notifications). The exception is Odoo, with a single
  alert whose threshold and recipients are configurable
  (https://www.odoo.com/documentation/master/applications/essentials/in_app_purchase.html). Turning them off: the market
  is split (GitHub and Vercel allow it; in Userflow there is nothing to set up); here they cannot be turned off, for
  simplicity: two emails a month at most.
- **Searching the help by its words** (ASSISTANT-F27, ASSISTANT-F28): the database's own full-text search, with each
  language's dictionary so that a word finds its other forms and the headings weighing more than the text
  (https://www.postgresql.org/docs/current/textsearch.html,
  https://docs.djangoproject.com/en/stable/ref/contrib/postgres/search/), with no external service nor a key to
  maintain.
- **Changing plan, on its screen and not in the chat** (ASSISTANT-F25): the assistants of business software work with
  the business's data and none lists changing the subscription among what it does. Square AI does not touch the account
  (https://squareup.com/help/gb/en/article/8516-use-ask-ai-to-get-insights-about-your-business); Shopify Sidekick
  (https://help.shopify.com/en/manual/shopify-admin/productivity-tools/sidekick), Toast IQ
  (https://support.toasttab.com/en/article/Toast-IQ-Overview) and Lightspeed AI
  (https://www.lightspeedhq.com/news/lightspeed-ai-expands-from-insights-to-action-with-new-agentic-capabilities-for-retail/)
  ask to approve each change, and the plan is not in their manuals. The plan is changed on its screen, which shows first
  what will be charged: Shopify (https://help.shopify.com/en/manual/your-account/manage-orgs-and-stores/manage-pricing-plan/change-plan),
  Microsoft 365 (https://learn.microsoft.com/microsoft-365/commerce/subscriptions/upgrade-to-different-plan), QuickBooks
  (https://quickbooks.intuit.com/learn-support/en-us/help-articles/downgrade-your-quickbooks-online-plan/00/290898) and
  WooCommerce Subscriptions (https://woocommerce.com/document/subscriptions/switching-guide/).

## Before you start

- Each provider's key goes in erplora.com's secret, in its variable: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`,
  `GEMINI_API_KEY`, `DEEPSEEK_API_KEY` or, Alibaba's (Qwen), `DASHSCOPE_API_KEY`. It counts once deployed.
- Each provider needs its key in the environment for its models to answer or be tried. Without any, the assistant
  does not answer and erplora.com works the same.
- The prices per million tokens of each model are typed by the staff: the providers' APIs do not give them. Without
  a price, the trial says the consumption and a cost of zero.
- The documentation search needs no provider: erplora.com's own database does it.
- The message allowance of each plan ("AI assistant messages a month") is typed in the admin of "Plans".

## Screens

### Admin: AI providers
List of the providers with their API, whether enabled, their "Key variable" and their "Key": "In the environment" or
"No key", never anything of the key. Each provider's page has, in "Connection", its address, the "Key variable" (one
of the five of the environment) and whether it has the key; no field lets a key be typed. Below, its models, with
their input and output price, their context and whether they are available. On top, "Choose models from the provider".

### Admin: Choose models from the provider
The list of conversation models the provider's API gives, with a "Keep" checkbox (ticked on those it already has),
their name and context, and the "Save the choice" and "Back to the provider" buttons.

### Admin: AI models
Every model of every provider, with its price, its context and whether it is available, to correct them. Each one's
page has, besides the "Input price" and the "Output price", the provider's "Cache read price" and "Cache write price"
(empty: the input price), and its "Reasoning": "Provider's default", "Off" or "On".

### Admin: Model that answers
One page for the assistant (its list opens it) and another one like it for the agent, "Model of the agent": "Model that
answers" and "Fallback model", each with the models that can answer (available and of an enabled provider), who made
the last change and "Save"; the agent's also has "Reasoning in Normal" and "Reasoning in Deep" ("Low", "Medium" or
"High"). Whoever may only look sees it without being able to change it. On top, the link to the other page and "Try a
model" (only for whoever may change it).

### Admin: Try a model
"Model" (those that can answer), "Message", "Tools" (optional, a list as in the example) and "Send". Below, "Answer": the model
that answers, the text as it arrives, the tools it asks for and a table with "Input tokens", "Output tokens", "Time"
and "Cost" (in dollars).

### Admin: Assistant usage records
One row per business, month, model and mode (a demo, one per model and mode in its whole life; an account, one per month
and model with the panel's assistant) with "Business, demo or account" (an account's, its email), "Month", "Model" (the name its
provider gives it; "Not recorded" in the rows from before it was kept), "Mode" ("Server" or "API": who runs the tools of the Hub's
assistant, ASSISTANT-F30; "Agent": the agent's replies, ASSISTANT-F31), "Messages", "Cost (USD)", "Input tokens",
"Cache read tokens", "Cache write tokens", "Output tokens", "Embedding tokens". On top, the search box (by the
business's name or address, by the demo's address, by the account's email or by the model) and the months; on the
right, the "By kind" filter ("Businesses", "Demos" or "Accounts"), the month's, the model's and the mode's. Each row opens to see
it whole, without being able to change it.

### Panel: Assistant
On every screen of erplora.com's panel with the session open, at the end of the top bar, the "Assistant" button (the
sparkles), pressed while the panel is open. The panel opens on the right: from 768 px wide it docks beside the screen,
which narrows and keeps working; on a phone it covers it over a veil. On top, "Assistant", "New conversation" (once there is one) and × ("Close"); in the middle, the conversation: without one, "Ask me about your businesses, your
invoices or your account." and three shortcuts ("Which businesses do I have?", "How much do I pay a month?" and "How do
I create a business?"); with one, the person's bubbles and the answers, with "Go to …" for the panel's screens they
name, what was done under each change ("Done: …", "Not done, cancelled: …") and "Report a problem". At the bottom, the
notice of how many messages are left (from 80 % of the month), the clip to attach and the
box "Write a message…" with "Send" ("Stop" while it answers). A change the model asks for opens the card
"Run this action?" on top, with "Cancel" and "Run it"; creating, deleting or changing the address of a business,
offering it to someone else or cancelling its plan also ask to type "CONFIRM".

## States of each screen

| State | What the person sees |
|---|---|
| Loading | The normal loading of an admin page; when trying a model, "Sending…" and the "Send" button off until it ends ("Done."). In the panel's assistant, the bubble "The assistant is writing" until the first word and "Stop" instead of "Send". |
| Empty | "0 AI providers" and the empty list; in "Assistant usage records", "0 assistant usage records" until a business's first message; a provider without a key says "No key"; without models that can answer, "No model can answer yet: add a provider with its key and choose its models." In the panel's assistant, "Ask me about your businesses, your invoices or your account." with its three shortcuts. |
| Error | In "Choose models from the provider", the reason in red: "This provider has no key in the environment: fill the variable its page names.", "The provider did not give its models: …" or "The provider listed no chat models."; on the pages, the error in red next to the field: "Use an https address: the provider's key travels to it." or, without "Key variable", "This field is required."; when trying a model, in red: "The model did not answer: …", "Too many tries in a minute: wait a moment and try again." or "The try could not be sent: check the connection and try again.". In the panel's assistant, under the question: "The assistant is not available right now. Try again in a few minutes." with "Try again"; with the month spent, "You have used all the assistant's messages of this month (30 of 30). They renew on …" and "Each business has its own assistant, with its own messages: open the business to keep asking there.", without "Upgrade plan"; without a connection, in the foot, "No connection: you can write, and send when it is back." |
| No permission | Without the gateway's permissions, the admin answers there is no permission; whoever may only look sees the pages, with their variable and whether they have the key, without being able to change them. "Assistant usage records" cannot be changed nor deleted, not even by a superuser. Without a session, the panel sends to sign in and there is no "Assistant" button; a session that ends mid-conversation says "Your session has ended. Sign in again to keep talking." with "Sign in again". |

## Flows

| ID | Flow | Status |
|---|---|---|
| ASSISTANT-F01 | Add an AI provider | done |
| ASSISTANT-F02 | See whether a provider has its key without it being seen | done |
| ASSISTANT-F03 | Talk to each provider in its own API | done |
| ASSISTANT-F04 | Choose a provider's models | done |
| ASSISTANT-F05 | Choose which model answers | done |
| ASSISTANT-F06 | Choose the provider and model of each turn | done |
| ASSISTANT-F07 | Try a model before it answers | done |
| ASSISTANT-F08 | See who changed the configuration of the AI | done |
| ASSISTANT-F09 | Give a provider its key from the environment | done |
| ASSISTANT-F10 | Change the encryption key without losing any credential | done |
| ASSISTANT-F11 | Know who calls and for which business | done |
| ASSISTANT-F12 | Answer an assistant turn live | done |
| ASSISTANT-F13 | Answer the same turn at once | done |
| ASSISTANT-F14 | Use erplora.com's tools and the business's | done |
| ASSISTANT-F15 | Refuse a turn with its reason | done |
| ASSISTANT-F16 | Stop a business that asks too much | done |
| ASSISTANT-F17 | Do not keep the conversation | done |
| ASSISTANT-F18 | Count the messages of each business's plan | done |
| ASSISTANT-F19 | Read the attachments of a question | done |
| ASSISTANT-F23 | Receive the report of an answer of the assistant | done |
| ASSISTANT-F24 | See what a business spent of the assistant | done |
| ASSISTANT-F25 | Answer the panel's assistant of an account | done |
| ASSISTANT-F26 | Count an account's messages with the panel's assistant | done |
| ASSISTANT-F27 | Search the documentation from the panel | done |
| ASSISTANT-F28 | Search the documentation from the Hub | done |
| ASSISTANT-F29 | Email an account that its messages with the panel's assistant are running out | done |
| ASSISTANT-F30 | Answer a turn whose tools the person's browser runs | done |
| ASSISTANT-F31 | Answer a turn of a business's agent | done |
| ASSISTANT-F32 | Count the replies of each business's agent | done |

### ASSISTANT-F01 Add an AI provider
Status: done
Actor: ERPlora's staff
Screen: Admin: AI providers
Steps:
1. In "AI providers", click "Add AI provider".
2. Type its name and a short identifier (for example "openai"), choose the API it speaks (OpenAI, Anthropic, Google Gemini or DeepSeek; a provider compatible with OpenAI's is "OpenAI" with its address) and, if it is not the provider's own, its address.
3. Choose the "Key variable", the one of the environment its key is read from: its API's (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` or `DEEPSEEK_API_KEY`) or, for Alibaba's Qwen, `DASHSCOPE_API_KEY`. Each provider of OpenAI's API reads its own.
4. Leave it enabled or off and save.
In: name, identifier, API, address, key variable, enabled, notes.
Out: the provider in the list, with its key if its variable has it (ASSISTANT-F09), ready for its models.
If it fails: an address that is not https is refused with "Use an https address: the provider's key travels to it." (only an address of the machine itself is accepted without https); without a key variable, "This field is required."; a repeated identifier is refused; without permission, the admin does not let in.
Involved: ASSISTANT-F02, ASSISTANT-F08, ASSISTANT-F09

### ASSISTANT-F02 See whether a provider has its key without it being seen
Status: done
Actor: ERPlora's staff
Screen: Admin: AI providers
Steps:
1. In "AI providers", the "Key" column of each provider says "In the environment" if its variable has a key, or "No key".
2. On the provider's page, "Connection" says the same next to its "Key variable".
3. Giving it a key, changing it or removing it is not done in the admin: it is done in the environment's secret (ASSISTANT-F09).
In: the provider and its key variable.
Out: whether the provider has its key. Neither the list, the page, the notices nor the log ever carry the key or any part of it.
If it fails: a provider without a key shows as "No key" and its models neither answer nor can be tried (ASSISTANT-F06); whoever may only look sees the same without being able to change the page; without permission, the admin does not let in.
Involved: ASSISTANT-F01, ASSISTANT-F09

### ASSISTANT-F03 Talk to each provider in its own API
Status: done
Actor: system
Screen: none
Steps:
1. When a model has to be called (an assistant turn, an admin trial or a provider's list of models), erplora.com prepares the call in the shape the provider's API asks: OpenAI (and those compatible with it), Anthropic, Google Gemini or DeepSeek, with the provider's key and address.
2. It sends the conversation with its instructions, its images, the tools offered (only one per answer) and the output maximum, and receives the answer live, piece by piece. It asks Anthropic to keep what it sends in its cache, in the order Anthropic reads it: the tools, the instructions and the conversation up to its last message. The next call of the same request starts the same way and Anthropic reads that start from its cache instead of processing it again; if only the instructions change, it still reads the tools. OpenAI, Gemini and DeepSeek keep by themselves what repeats at the start. If the model has its reasoning "Off" or "On" (ASSISTANT-F04), it is told so in its provider's words: OpenAI's models from gpt-5.1 on and gpt-6, their reasoning effort (off, none; on, the medium one, and the call goes through OpenAI's Responses API, the only one that lets them reason and use tools at once); Qwen and DeepSeek served by Alibaba, whether they think; Claude, whether it thinks (Claude Sonnet 5.5 is turned off leaving only its notes between tools). What a model does not take is not told, and it answers as by default: Claude Opus 5.5, Fable and Mythos always think; the Claude models from before 4.6 are not turned on that way; OpenAI's other models, Gemini and DeepSeek's own API are told nothing. With "Provider's default" nothing is told. What the model thought is not sent back in the next round: it answers without it.
3. It translates what each provider answers into the same for all: the text as it arrives, each tool the model asks for with its complete data, the input consumption (all of it, and of it what the provider's cache read and wrote, when it says so) and the output consumption (and of it what the model thought before answering, when it says so; the log line of each call writes it down), and how it ended (normally, because it asked for a tool, for length or by the content filter).
4. For the list of models, it asks the provider for its conversation models, page by page, and leaves out those that do not converse (voice, images, text fingerprints).
In: the provider's API, address and key (the one of its variable of the environment); the model, the conversation, the instructions and the tools.
Out: the text, the tools asked for, the consumption and the end of the turn, the same whatever the provider; or the list of conversation models.
If it fails: if the provider refuses the key or the request, the turn ends with its reason and is marked as a failure repeating does not fix; if it does not answer, takes too long, is overloaded or limits the pace, it ends with a failure another attempt can fix (to move to the fallback model); the reason never carries the key. If erplora.com cannot load its trusted certificates (`SSL_CERT_FILE` names a file that is not there or holds none), the call never goes out: it ends with a failure repeating does not fix, and its reason and the server's log name the variable and the file. A provider without a key or with an unknown API is not called.
Involved: ASSISTANT-F04, ASSISTANT-F06, ASSISTANT-F07

### ASSISTANT-F04 Choose a provider's models
Status: done
Actor: ERPlora's staff
Screen: Admin: AI providers, Admin: Choose models from the provider, Admin: AI models
Steps:
1. On the provider's page, click "Choose models from the provider": erplora.com asks the provider's API, with its key, which conversation models it has.
2. Tick the ones that stay (those it has come ticked) and click "Save the choice".
3. Back on the page with the summary, for example "Local: 1 new, 0 kept, 1 removed, 0 in use by the policy.": the ticked ones are available and the rest are removed, except those the answering model uses, which stay.
4. On the page or in "AI models", type each model's input and output price (dollars per million tokens), correct its name or context, untick "Forced tool" if the model does not accept being made to call a given tool (one that reasons by default, such as Qwen 3.7 Plus), choose its "Reasoning" ("Provider's default", as its provider decides; "Off" or "On", to compare models on equal terms; ASSISTANT-F03 says which models cannot be told), or turn it off.
In: the provider with its key in the environment; the choice of models; the prices.
Out: the provider's models, exactly the chosen ones plus those in use (`assistant.model.selected`, with how many were created, kept, removed and protected).
If it fails: without its key in the environment, "This provider has no key in the environment: fill the variable its page names." and nothing is asked of the provider; if the provider refuses the key or does not answer, "The provider did not give its models:" with its reason; if it has no conversation models, "The provider listed no chat models."; without permission to see providers and to add and remove models, the admin does not let in; a model in use by the answering model cannot be deleted.
Involved: ASSISTANT-F03, ASSISTANT-F05

### ASSISTANT-F05 Choose which model answers
Status: done
Actor: ERPlora's staff
Screen: Admin: Model that answers
Steps:
1. Open "Model that answers" (from the assistant's front page or its list, which leads straight to the page).
2. Choose the "Model that answers" and, if wanted, a different "Fallback model", among the available models of the enabled providers.
3. Click "Save": "The model that answers was saved."; the next assistant turn already uses this choice and who changed it stays.
4. The agent has its own choice: from the link "Model of the agent" of that page, choose its model and its fallback the same way, and how hard it thinks at each level the business chooses: "Reasoning in Normal" (to start with, "Medium") and "Reasoning in Deep" (to start with, "High"). To start with, GPT-6 Luna answers with Claude Haiku 5.5 as its fallback, if the gateway keeps them (without GPT-6 Luna, Haiku 5.5 alone). "Save" says "The model of the agent was saved." and the agent's next turn already uses it, with no deploy. Each choice changes only its own: the agent never answers with the assistant's nor the assistant with the agent's.
In: the model that answers and the fallback one, of the assistant or of the agent, and the reasoning of each level of the agent.
Out: the choice of the whole platform for the assistant or for the agent (`assistant.policy.updated`, with which of the two, both models and the reasoning of each level).
If it fails: a model that is off, of a provider that is off or that no longer exists is refused with "This model cannot answer: it is off, its provider is off or it does not exist."; the fallback equal to the first, with "The fallback model must be another model."; a fallback without a model that answers, with "Choose the model that answers before its fallback."; if the chosen model is turned off later, the page warns "The model that answers is off or its provider is: choose another one."; whoever may only look does not see "Save" and, if they try, nothing is saved; without permission, the admin does not let in. Nobody adds nor deletes these choices, and a model in use by either of them cannot be deleted.
Involved: ASSISTANT-F04, ASSISTANT-F06, ASSISTANT-F31

### ASSISTANT-F06 Choose the provider and model of each turn
Status: done
Actor: system
Screen: none
Steps:
1. Every assistant turn reads again which model answers and which one is its fallback, with each provider's key in the environment; so another choice already counts on the next turn, without restarting anything, and a key changed in the environment as soon as it is deployed.
2. A model that is off, one of a provider that is off and one of a provider without its key in the environment are skipped; in a turn that requires a tool, so is one that does not call tools or does not accept a required one and, if the turn carries a photo or a scanned PDF, one that does not see images. The turn starts with the first one left and says which model answers.
3. If its provider fails before answering anything (down, overloaded, limiting the rate or refusing the key), the turn passes to the fallback model and warns of the change with its reason; if it had already started answering, the turn ends with the failure, because the person already saw the start of the answer.
4. When a model is tried from the admin, the turn goes to that model alone, without fallback.
In: the model that answers and its fallback (or the model being tried) and their providers' keys.
Out: the model that answers the turn and, if its provider fails before answering, the notice of the switch to the fallback model.
If it fails: without a model that answers, "No model answers yet: choose one on the page “Model that answers”."; if none of the chosen ones can be used (their providers have no key in the environment), "No model can answer: the providers of the chosen models have no active key."; a model being tried that is off, or of a provider that is off, "This model is off or its provider is: turn them on to use it."; if all of them fail, the turn ends with the reason of the last one; the staff only try a model with permission to change the model that answers.
Involved: ASSISTANT-F03, ASSISTANT-F05, ASSISTANT-F07

### ASSISTANT-F07 Try a model before it answers
Status: done
Actor: ERPlora's staff
Screen: Admin: Try a model
Steps:
1. On "Model that answers", click "Try a model".
2. Choose the "Model", write the "Message" and, to see how it asks for tools, write in "Tools" a list of tools with their name, as in the example.
3. Click "Send": "Sending…" shows, then the model that answers and its answer as it arrives, with the tools it asks for. The model reasons as its "Reasoning" says, as in a turn.
4. At the end, "Done." and the table with "Input tokens" (all of the input, also what the provider's cache read or wrote), "Output tokens", "Time" and "Cost" (with the model's prices, the cache's too).
In: the model, the message and the tools.
Out: the model's answer with its usage, its time and its cost; the try stays in the audit trail with who made it, how long the message was and how many tools it had, never the message (`assistant.model.tried`). No business, quota nor conversation is touched.
If it fails: without a model of the list, "Choose the model to try from the list."; without a message, "Write the message to send."; badly written tools, "The tools are not well written: write a list of tools as in the example, each with its name."; a model that is off or of a provider that is off, "This model is off or its provider is: turn them on to use it."; a provider without its key in the environment, "No model can answer: the providers of the chosen models have no active key."; if the provider fails, "The model did not answer: …" with its reason, never the key; more than 10 tries in a minute, "Too many tries in a minute: wait a moment and try again."; without network, "The try could not be sent: check the connection and try again.". Only whoever may change the model that answers tries one (each try spends ERPlora's key); without that permission, the admin does not let in.
Involved: ASSISTANT-F05, ASSISTANT-F06

### ASSISTANT-F08 See who changed the configuration of the AI
Status: done
Actor: ERPlora superuser (or a team member allowed to see the log)
Screen: erplora.com's admin › "Audit log"
Steps:
1. Every addition, change or removal of an AI provider (also the variable its key is read from), of a model (its prices, whether it is available) and of the model that answers is written down: what changed, from which value to which, when, who did it and from which address.
2. Every try of a model is written down as an access to that model, with who made it, how long the message was and how many tools it had.
3. Open "Audit log" in the admin, filter by resource type or search, and open an entry to see its changes.
In: the changes to the configuration of the AI, made from the admin or by erplora.com's commands.
Out: one entry per change in the same audit log as the accounts, the charges and the fiscal documentation.
If it fails: a provider's key is never written down, since it is in no row; nor is the message of a try. Nobody can create, change or delete an entry by hand, and a team member without the permission cannot open the log.
Involved: ACCOUNTS-F36, ASSISTANT-F01, ASSISTANT-F07

### ASSISTANT-F09 Give a provider its key from the environment
Status: done
Actor: ERPlora's staff who deploy erplora.com
Screen: none (the secret of erplora.com's environment)
Steps:
1. Put the provider's key, created in its console, in erplora.com's secret, in the variable the provider's page names: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `DEEPSEEK_API_KEY` or `DASHSCOPE_API_KEY` (Alibaba's Qwen).
2. Deploy erplora.com: the provider shows "In the environment" and its models answer from the next turn.
3. To change it, put the new one in the same variable and deploy; to remove it, leave it empty and deploy: the provider shows "No key" and stops answering.
In: the key in its variable of the environment.
Out: the provider with its key; no other place keeps it, neither the database nor the admin.
If it fails: an empty variable leaves the provider without a key and the turn passes to the fallback (ASSISTANT-F06); without any key, the assistant does not answer and erplora.com starts the same; a key the provider refuses shows as its reason when trying the model or choosing its models, never the key.
Involved: ASSISTANT-F01, ASSISTANT-F02, ASSISTANT-F06

### ASSISTANT-F10 Change the encryption key without losing any credential
Status: done
Actor: ERPlora's staff, on erplora.com's command line
Screen: none
Steps:
1. Put the new encryption key as the current one and leave the old one as the previous one (which only reads), and deploy erplora.com.
2. Rehearse the change: it says how many values would be encrypted again in each place, writing nothing.
3. Run the change: every value kept with the key of the credentials (WhatsApp's tokens and PINs; the AI providers' keys are not in the database) is encrypted again with the new key; those already are stay as they are.
4. If it ends without errors, remove the previous key: every credential still reads.
In: the new key and the old one.
Out: every credential encrypted with the new key (`assistant.encryption.rotated`, with how many changed, how many already were and how many could not be read).
If it fails: a value neither key opens is never written: its row is named and the change ends with an error, so the previous key is not removed while something needs it (bring back the key that encrypted it or type the value again, and repeat). Without the encryption key nothing changes. It never shows a value nor its encryption, and no date of the rows moves.
Involved: none

### ASSISTANT-F11 Know who calls and for which business
Status: done
Actor: the Hub's assistant of a business (or of a demo)
Screen: none
Steps:
1. Every time a business's assistant asks erplora.com for something (a turn, the allowance left, a documentation search or a report), the request is signed with the secret the Hub and erplora.com share, with its time, and says which business it is for: its address, its identifier or, for a demo, the demo's address.
2. erplora.com checks the signature and that it is not older than five minutes before reading anything else.
3. It looks for the business: it must exist and be working (active, or with a payment pending in its grace days); a demo is recognised by its address, and ERPlora's own business (HUBS-F39), though it has no plan, like any other.
4. With the business recognised, the request goes on: the rate limit, the allowance and what it asked for apply to that business and to no other.
In: the signature and its time, the business (or the demo) and what it asks for.
Out: the business or the demo the answer is for; no business sees nor spends another's allowance.
If it fails: without a signature, with a bad one, a stale one or one of another secret, it is refused as unauthorised; a business that does not exist or was already deleted, as unknown; one being prepared, suspended or being deleted, as inactive; a request that is not what each door expects is refused saying which fields fail; anything other than a submission is refused; a body over its door's size is refused without keeping it. None of that spends messages nor the rate limit.
Involved: ASSISTANT-F16, ASSISTANT-F18

### ASSISTANT-F12 Answer an assistant turn live
Status: done
Actor: the Hub's assistant of a business
Screen: none
Steps:
1. The person writes to the Hub's assistant; the Hub sends erplora.com the whole conversation (it is its own: it lives in the person's browser), its instructions and the tools the business offers.
2. erplora.com prepares the conversation: its instructions are the only system ones, and the rules of erplora.com's tools go before their last paragraph, the person's language, which is so the last thing the model reads; the request in progress and the one before (each message of the person with what answered it) go whole; of the older ones, what their tools returned goes as a short note, which says that the call went through, that the model had its result when it answered and that, to say how things are now, it has to read them again; what was refused, turned down or failed keeps its error, so that it is never told as done; and only the newest that fit in about 16,000 tokens go; the answer of a tool nobody asked for goes, and so does the request for a tool that was left without its answer (a turn cut half way, by reloading the page or by the network dropping, leaves it so); the attachments become what the model can read.
3. It takes a message from the business's allowance and sends the turn to the model that answers (or to its fallback, if its provider fails before answering anything).
4. It sends the answer back live, piece by piece, and each tool of the business the model asks for; at the end, the whole answer with its consumption, what the business has left of its allowance and the close.
5. If the model asked for tools of the business, the turn ends there with a continuation pass: the Hub runs them and sends the same conversation back, with the model's message that asked for them, their results and that pass, and that return spends no other message.
6. If the Hub needs the answer in a fixed shape (the data it reads from an invoice or a receipt), it names one of its tools as the one the model has to call: erplora.com passes it to the provider as required, and in that turn it offers none of its own tools nor tells the model of them. A model that does not call tools or does not accept a required one does not answer that turn: its fallback does if it accepts it, and if none that accepts it is left and the one answering fails in passing, the failure notice says it is worth repeating. If that turn carries a photo or a scanned PDF, only a model that sees images answers it, because there is nobody to tell that the model cannot see them: the fallback, if the one answering does not see images, and if none is left, the turn is refused without spending a message. Without a required tool, the turn is the usual one, its fallback included.
In: the business, the conversation, the instructions, the business's tools, the one the model has to call if the Hub names it and, when answering some tools, its continuation pass.
Out: the text as it arrives, the tools the business has to run, the turn's consumption and the allowance left (`assistant.message.claimed`; what it spent, `assistant.usage.recorded`). erplora.com's log keeps one line for each call to the model (`assistant.turn.model_call`) with who asked for it, the provider and the model that answered, how many tools it carried, the characters of their specifications, of the instructions, of the conversation and of the tools' results, and the input tokens (all the input), those read from and written to the provider's cache and the output ones; it serves to measure what each change to what the model is sent saves.
If it fails: what is known before calling the model is a refusal and spends no message (see ASSISTANT-F15); if the provider fails after starting, the turn ends with a failure notice that says whether it is worth repeating; if the turn did not answer anything, its message goes back to the allowance, also if the Hub cuts the connection halfway. A continuation pass already used, expired (15 minutes), of another business, of other tools or of another conversation is not valid, nor is it when the return does not end with the model's message that asked for exactly those tools followed by their results: that return spends a message.
Involved: ASSISTANT-F06, ASSISTANT-F13, ASSISTANT-F14, ASSISTANT-F15, ASSISTANT-F17, ASSISTANT-F18, ASSISTANT-F19

### ASSISTANT-F13 Answer the same turn at once
Status: done
Actor: the Hub's assistant of a business
Screen: none
Steps:
1. When the Hub does not need to see the answer as it arrives (a task of the Hub itself, a message that is not painted), it sends the same turn as in ASSISTANT-F12 to the door that answers at once. That is how the "Ask the assistant" step of one of the business's automations arrives, with nobody in front: one more turn, which differs from the chat only in not searching the web, because this answer is kept (step 2).
2. erplora.com does the same as live: it prepares the conversation, takes the message from the allowance, calls the model (or its fallback) and runs its own tools, except the web search: the Hub keeps this answer (in the run and in the log of its step) and Brave's terms do not allow keeping its results, even in part. Here it is not offered and the model is not told of it.
3. It sends back at once the whole answer, the tools the business has to run with their continuation pass, the consumption and the allowance left.
4. When a tool the chat asked for needs the model to do its work in the Hub (the calculation of a Reports block, REPORTS-F02), the Hub opens a turn of its own for it, through either door, with that tool's mark: the continuation pass the chat's turn gave it and the call it works for. That turn is the same request of the person: it spends no message, even if the chat's was the last one of the month. Correcting what it wrote, answering its tools with its pass, does not either.
In: the same as the live turn and, if it does the work of a tool of the chat, its mark.
Out: the whole answer with its consumption, its continuation pass and the allowance left (`assistant.message.claimed`; what it spent, `assistant.usage.recorded`).
If it fails: the refusals before the model, the same as live; if the provider fails, a gateway error with its reason, whether it is worth repeating and the allowance left, and the message goes back to the allowance if nothing was answered. An automation's step spends the same as the chat: its first turn, one message; the turns that answer all its tools (also those that were not made) with their continuation pass, none; if they answer after the pass's 15 minutes (a change that waited for a person's yes), one. If the model asks to search the web although it is not offered, nothing is searched: it gets the reason to say so, the Hub sees nothing and nothing of what each business has for searching is spent. A tool's mark serves only once per tool: one already used, expired (the pass's 15 minutes), of another business or of a tool the chat did not ask for does not serve, and that turn spends a message; using it does not use up the pass, which still serves for the chat's return. A mark missing the pass or the call is refused saying what is missing.
Involved: ASSISTANT-F12, ASSISTANT-F14, ASSISTANT-F15, ASSISTANT-F18 and, in the Hub, FLOW-F39 and REPORTS-F02

### ASSISTANT-F14 Use erplora.com's tools and the business's
Status: done
Actor: the Hub's assistant of a business
Screen: none
Steps:
1. In each turn, the model can use the business's tools (those the Hub sends: find a customer, create an appointment…) and erplora.com's: today's date, time and weekday, in the time zone it asks for; what one currency is worth in another, at the European Central Bank's reference rate and its date; and, if erplora.com has the search engine's key, searching the web in the person's language (in Spanish, in Spain). Searching the web belongs only to the chat, the Hub's and the panel's: an automation does not search (see ASSISTANT-F13).
2. If the model asks for a tool of erplora.com, erplora.com runs it and gives it the result without the Hub seeing anything. What it writes afterwards goes in a paragraph of its own, never glued to what it wrote before asking for it, in the chat and in what an automation keeps.
3. If it asks for one of the business, the turn passes it to the Hub to run it (see ASSISTANT-F12); if it asks for several in the same answer (count the products and the customers), it passes them all at once. If the same answer mixes tools of erplora.com with the business's, erplora.com runs its own and tells the model the business's were not done, for it to ask for them again on their own: none is lost.
4. The model is asked again at most five times in a turn; in the last one erplora.com's tools are no longer offered and it has to answer.
5. An answer with what the exchange rate or the search gave says where it comes from: if the model names no source, erplora.com writes its address below the answer. The model only gives the web addresses a tool returned in the turn, and erplora.com tells the Hub and its panel which ones its tools looked up, so that the chat flags an address that does not come from there.
In: the business's tools and the model's questions.
Out: the result of each tool of erplora.com for the model; its consumption adds up to the turn's and spends no other message.
If it fails: a tool of erplora.com that fails gives the model the reason to answer with, never a failed turn; a service that is down, takes too long or answers something unusable, a currency with no published rate, a search with no results or too many requests from a business: the model gets the reason and no figure, to say so without inventing one; a tool of the business named as one of erplora.com's is run by erplora.com; without the search engine's key, the search is not offered and the rest works the same; in an automation it is not offered either, and if the model asks for it, it is not done. The exchange rate is a reference to inform: it changes the amount of no charge or invoice.
Involved: ASSISTANT-F12, ASSISTANT-F13, ASSISTANT-F17, ASSISTANT-F23, ASSISTANT-F25, PUBLIC-F20

### ASSISTANT-F15 Refuse a turn with its reason
Status: done
Actor: the Hub's assistant of a business
Screen: none
Steps:
1. Before calling the model, erplora.com checks the turn: its form, its size, that there is a model that can answer and that the business has allowance left.
2. If something does not fit, it refuses the turn without calling the model and without spending any message, with a code the Hub translates to its text and whether it is worth repeating.
3. If the allowance is spent, the refusal says how many messages were used out of how many, when they come back and that a plan up is needed for more; in ERPlora's own business, which has no plan to go up to, it does not offer it.
In: the turn.
Out: a refusal with its code: allowance spent, no model to answer, provider not configured, no model that accepts the required tool (`assistant.tool_choice_unsupported`), none that sees the photo or the scan of a turn with a required tool (`assistant.vision_unsupported`), conversation or attachment too big, or a form that is not the expected one.
If it fails: an unexpected failure is sent back as an internal error worth repeating, without details; neither the provider's key nor its words ever go out.
Involved: ASSISTANT-F12, ASSISTANT-F13, ASSISTANT-F18, ASSISTANT-F19

### ASSISTANT-F16 Stop a business that asks too much
Status: done
Actor: the Hub's assistant of a business
Screen: none
Steps:
1. Each door of the assistant has a maximum of requests per hour for each business (and for each demo): 600 turns and allowance queries, 600 documentation searches and 60 reports.
2. Only a request with a good signature and of a working business counts: a fake request spends nobody's limit.
3. Over the maximum, the request is refused and it says how many seconds are left before asking again.
In: each business's requests.
Out: the request served or stopped; one business's limit does not stop another.
If it fails: a stopped business waits what it is told and tries again; the maximums change in erplora.com's environment without touching the code.
Involved: ASSISTANT-F11

### ASSISTANT-F17 Do not keep the conversation
Status: done
Actor: system
Screen: none
Steps:
1. Each turn's conversation arrives with the request, is used to call the model and is forgotten at the end.
2. erplora.com only notes what was spent: the business's messages, tokens and cost in the month and, in its log, the figures of each call to the model (how many tools, how many characters of each part and how many tokens), without a word of what it was sent.
3. If the provider fails, erplora.com's log only notes the status of the provider's answer, never its words (they may quote the conversation).
In: the turn's conversation.
Out: the answer for the Hub and what was spent; neither the database, nor the logs, nor the audit log keep a word of the conversation, its attachments nor what was searched on the web; what a search returns only reaches the model, in that turn, and neither its title nor its address is kept.
If it fails: if something of the conversation reached a log, a test catches it before it ships.
Involved: ASSISTANT-F12, ASSISTANT-F14, ASSISTANT-F19, ASSISTANT-F23

### ASSISTANT-F18 Count the messages of each business's plan
Status: done
Actor: the Hub's assistant of a business
Screen: none
Steps:
1. A business's allowance is that of the plan it has now ("AI assistant messages a month"); 0 is none, never unlimited. A demo has 10 messages in its whole life. ERPlora's own business (HUBS-F39), which has no plan nor charge, has 5,000 a month, fixed.
2. Each message the person writes spends one when the turn starts, before calling the model; if two turns arrive at once with a single message free, only one passes.
3. If the turn does not answer anything (the provider fails, the Hub cuts), the message goes back to the month it was taken from.
4. Each turn adds its tokens and its cost to the business's month; the tools are measured but spend no messages.
5. The Hub asks how much is left (how many were used, out of how many and when they come back) and shows it; the close of each turn brings the same figures. The allowance comes back on day 1 of each month at 00:00 UTC; a demo's does not come back.
In: the business (or the demo) and its plan.
Out: the message taken or given back and what was spent in the month (`assistant.message.claimed`, `assistant.message.released`, `assistant.usage.recorded`).
If it fails: with no free messages, the turn is refused with the allowance spent and the offer of a plan up, except in ERPlora's own business (see ASSISTANT-F15); there are no packs of loose messages: more messages is a plan up. The agent's replies do not spend these messages: they have their own allowance (ASSISTANT-F32).
Involved: ASSISTANT-F12, ASSISTANT-F15, ASSISTANT-F24, ASSISTANT-F32, HUBS-F05

### ASSISTANT-F19 Read the attachments of a question
Status: done
Actor: the Hub's assistant of a business; the person with an account on erplora.com, in the panel's assistant
Screen: none
Steps:
1. The person attaches images or documents to their question; the Hub, or erplora.com's panel, sends them inside the turn.
2. An image (PNG, JPEG, WebP or GIF) goes to the model as it is if it sees images; if it does not, the model gets a note in its place.
3. A PDF of up to 20 pages goes to the model as it is if it sees images, and the provider reads it whole: its text and what each page shows, a scanned delivery note or invoice with no text in it too. One of more than 20 pages reaches any model as its text, because a whole one is paid page by page on every message of the conversation; for a scan with no text, it gets a note that asks for only the pages that matter. If the model does not see images, it gets the PDF's text or, for a scan with no text, a note that it could not be read. In a turn that requires a tool there is no note: a photo or a scan is answered only by a model that sees images (ASSISTANT-F13).
4. The other documents (Word, Excel, text, CSV, Markdown or a .json file) become their text (a Word document, with its tables in their place and a line per row; a spreadsheet, sheet by sheet) and the model reads it with its name.
5. Everything happens in memory: nothing is downloaded from any address nor written to disk.
In: the question's images and documents.
Out: what the model can read of each attachment, or a note if it cannot be read.
If it fails: an attachment of more than about 9 MB or more than 20 attachments in a conversation refuse the turn as too big, cutting nothing and spending no message; a broken document, a protected one, one of a type that is not read or that would grow too much when opened is a note for the model, never a failed turn; a PDF the provider does not accept ends the turn with the notice that the provider refused the request, spending no message; an image or a document given by an address is not downloaded; the file's name reaches no log.
Involved: ASSISTANT-F12, ASSISTANT-F15, ASSISTANT-F17, ASSISTANT-F25

### ASSISTANT-F23 Receive the report of an answer of the assistant
Status: done
Actor: the Hub's assistant of a business
Screen: none
Steps:
1. The person marks an answer of the assistant as incorrect, harmful, not doing what was asked or something else, and adds, if they want, a comment.
2. The Hub —or erplora.com's panel, with its own assistant (ASSISTANT-F25)— sends erplora.com the report with the question, the answer and whether its turn brought pages from the web. erplora.com says so as it closes each round of the turn, and the chat keeps it with the answer in the tab, also after reloading it: one round that brought pages is enough, even if the continuation after the tools brought none. If the chat does not know (a conversation from before the mark, or a round that was writing when it was stopped), it does not say.
3. erplora.com mails it to ERPlora's support mailbox with the business, the reason, the mode it was answered in (the server's if the Hub does not say), the comment, the question and the answer (each text, at most 4,000 characters), and keeps nothing.
4. If the turn brought pages from the web, or the Hub does not say where the answer came from while the search is on, the mail carries everything but the answer: in its place it says it was left out because it may quote the web, and to ask the question again to see it. Brave's terms do not allow keeping its results, not even in part, and a mailbox keeps; their address and title are part of them too, so the sources do not go either.
5. If the same answer of the same business is reported again within 24 hours (a double tap, a retry), no other mail is sent.
In: the business, the reported answer, whether its turn brought pages from the web, the reason, the comment and the question.
Out: the mail in the support mailbox, or the notice that it had already been sent (`assistant.report.sent`).
If it fails: if the mail cannot leave, it says it could not be sent and to try again in a moment, and it can be sent again; a reason that is not one of the four is refused; a business that stops working (deleted or suspended) while its report arrives sends nothing and gets the same answer as in any other call (ASSISTANT-F11).
Involved: ASSISTANT-F11, ASSISTANT-F14, ASSISTANT-F16, ASSISTANT-F17

### ASSISTANT-F24 See what a business spent of the assistant
Status: done
Actor: ERPlora's staff
Screen: Admin: Assistant usage records
Steps:
1. In erplora.com's admin, open "Assistant usage records".
2. Search the business by its name or its address (the demo by its address, the account by its email), or filter "By kind" ("Businesses", "Demos" or "Accounts"), by month, by model and by mode.
3. Read its rows of the month, one per model and mode: "Model", "Mode" ("Server", "API" in the turns of ASSISTANT-F30 and "Agent" in the agent's, ASSISTANT-F31, whose "Messages" are its replies), the "Messages" of the allowance asked of it, "Cost (USD)" (with that model's prices: what was read from the provider's cache and written to it, at its own, and the rest of the input at the input's), "Input tokens" (all of the input), "Cache read tokens" and "Cache write tokens" (of the input, what the provider read from its cache and what it wrote to it), "Output tokens", "Embedding tokens". The assistant's allowance of the month counts the messages of all its models and of its two modes, and the agent's, only its rows; when the fallback model answered, the message stays in the row of the model it was asked of and the tokens and the cost go to the fallback's.
4. Open the row to see it whole, with when it was created and when it changed.
In: the business, the demo or the account and the month.
Out: what the business (or the account) spent in the month with each model and mode, without being able to change it.
If it fails: nobody can add, change nor delete a row, not even a superuser (deleting the month's row gave the business its whole allowance back); a team member without the permission to see it does not enter.
Involved: ASSISTANT-F18, ASSISTANT-F26, ASSISTANT-F30, ASSISTANT-F32

### ASSISTANT-F25 Answer the panel's assistant of an account
Status: done
Actor: the person with an account at erplora.com
Screen: Panel: Assistant
Steps:
1. The person, signed in to erplora.com's panel, presses "Assistant" at the end of the bar and the assistant's panel opens: beside the screen from 768 px, on top of it on a phone. Without a conversation, they see "Ask me about your businesses, your invoices or your account." with three shortcuts.
2. They write to the assistant (to speak, with the microphone of their device's keyboard, which writes in the box) or press a shortcut ("Which businesses do I have?", "How much do I pay a month?", "How do I create a business?"); until the first word of the answer they see the bubble "The assistant is writing".
3. erplora.com offers the model the panel's tools this account may use (its businesses and their people, the plans, its invoices and subscriptions, its account, the catalogue of apps), first those of what was asked, and always the list of its businesses; last, the search of the rest, the same as the Hub's assistant's. If none of the tools it is offered does what was asked ("everything's way too bright at night, can you darken this screen?" names no theme), the model searches for the task among all the account's and the next round offers it what it found; the instructions ask it not to answer that something cannot be done, that there is none, that it does not know or that it is not its own without having searched for it, nor to take what the account has from the list of businesses or the documentation; it never finds one the account may not use nor, where nothing is sold, the Store's: there, if what it searches for is the Store's (the catalogue of apps, cancelling a plan or undoing the cancellation), the search gives the model the sentence of erplora.com to answer with.
4. A read the model asks for runs on its own, as the person themselves: it never sees a business that is not theirs. The model also knows the names of the account's businesses, never another's, because a name like «Base Camp» does not say it is a business: «QA Base ahora lo voy a llevar en inglés» or «switch Base Camp to Spanish» show the card of that business's language (HUBS-F15), and «cámbiame a inglés», the one of the account's language (ACCOUNTS-F22).
5. A change the model asks for stops at the card "Run this action?", which says what it will do, where (the panel's screen: "Businesses", "Billing", "Account" or "Store") and with which data, naming the business by its name and the country by its own in their language ("Country: Spain"), each datum as its screen calls it and shows it (the business type, "Business type: Cafeteria"; the time zone, "Time zone: Canaries (Western European Time)"; the address, whole, "Web address: barmanolo.erplora.com") and the session it closes by its device, its browser and its IP address; the billing details of a business are changed "in Billing", where they are seen (BILLING-F01), and the card that deletes a business only says which one; and the rest the model picked from a list as that list said it, never by its id: a person of the business or their invitation by their name or, without one, their email ("Cancel invitation in Businesses: marina@correo.com"; when offering a business, "Offered to: Tom Ruiz"), an API key by its name, an invitation to the account or a business offered to it by that business, and a transfer the account offered by the email of who receives it; what no list told it does not show; a value of a closed list (the language, the theme, the country) carries the name of its datum in front also when it goes first, because alone it does not say what changes: "Change preferences in Account: Language: Español", never a bare "Español"; the same goes for the account's first or last name (ACCOUNTS-F21), which may be changed apart: "Change profile in Account: Last name: García"; it is only done if the person presses "Run it", and "Cancel" changes nothing. Creating, deleting or changing the address of a business, offering it to someone else or cancelling its plan also ask to type "CONFIRM". When cancelling the plan, the card first shows what Billing's "Cancel the plan" dialog says (BILLING-F13): the plan it stays on and until which day it is paid (the business's own day), that it then moves to Free, which modules turn off that day, how many people and devices Free covers against the people it has now and, if there is one, the unpaid invoice, which stays owed. Changing plan is not done from the chat but in the Store (BILLING-F11), which shows first what will be charged: the assistant says it is done there and links it.
6. With what the tools returned, the model answers live, piece by piece, in the person's language, also what it writes before or between its look-ups, and names each thing as the screen shows it: a business or a person by its name and a datum by what it means, never by its identifier nor by the internal name its tool gives it; the apps a plan lets a business have turned on at once, as the business's summary does (HUBS-F21): with their number only when it limits, and "Unlimited" when the catalogue does not reach it; and an hour on the clock of the person's device, the one the screens show it on (the session Security shows at 13:41 was used at 13:41). The answer that stays is its last message, the one that asks for no more tools, and the instructions ask it to write it whole there: what it writes beside a look-up or a change it asks for is its working note, seen while it writes it and gone from the bubble when it asks for the tool, even if it wrote it in English (the conversation the model reads keeps it). The card is a change's only question: the model does not ask in its text whether to make it nor writes a summary for it to be approved, and only asks for a datum the change needs, that no tool gives and the person has not said. It links the panel's screen where what it cannot do is done, after searching for it ("Go to Businesses"…); for the data inside a business (sales, products, the till) and changing it, it says to open the business and ask its assistant, but how something is done, also inside a business, it answers from the documentation (see ASSISTANT-F27); the invitations the account got and the transfer of a business, the one it offered or the one offered to it, it reads before saying there are none; the people with access to a business and its invitations are the panel's (HUBS-F29). Under the answer stays what was done of each change ("Done: Create business in Businesses", "Not done, cancelled: …"). If the answer tells as done a change that was not made (after "Cancel", "Created Café Triana" or "Your screen should now be darker"), under it also comes "No action was completed in this answer. If there is a “Done” receipt further up, that was done."; saying it was not done, when something was created or how it found what it only looked up ("QA Base is already created and running", after reading the businesses) does not bring it, nor does telling how something is in an answer that says nothing changed when no change was tried; what it says it did itself ("I created…") still brings it. In the account opened from the app, where nothing is sold or charged, to what the person asks about plans (taking them, changing them, cancelling them or undoing the cancellation), prices, the catalogue of apps or one of its apps, a business's modules or extras, promo codes, payments or the card it answers, without a link nor sending them to another screen of the panel, "To change your plan or add modules, go to erplora.com in your browser." (with an unpaid invoice, "To pay it, go to erplora.com in your browser."), even if the documentation explains it; looking at invoices and subscriptions and editing the fiscal details are done there.
7. From 80 % of the month's messages, the panel's foot says how many are left and when they come back (see ASSISTANT-F26). With a keyboard and a mouse it opens with the cursor in the box (not on a touch screen, so the keyboard does not cover the screen). The panel closes with ×, Escape, the veil or the same button, and a focus that was inside goes back to the button; the device remembers whether it was left open, but the panel shows only on the screens that have its button: the Entrance, where the business is chosen, and the other screens without the panel's bar (the second factor, «Confirm it's you», the invitations, signing out) are always seen without it over them, on a phone too, and the next screen of the panel finds it as it was left. The conversation is forgotten when the session is closed.
In: the conversation (it lives in the person's browser), the tools the model asked for and the person's answer to its card.
Out: what was done and its result, the card of the change that waits, the text as it arrives, the allowance left and the close; what each tool does leaves its own trace (`hubs.business.created`…), never the conversation.
If it fails: without a session, the panel sends to sign in and there is no "Assistant" button, and a session that ends mid-conversation asks to sign in again; with the month's allowance spent, the first notice is the allowance spent, with how many were used and when they come back, and that each business has its own assistant, without "Upgrade plan" (see ASSISTANT-F26); with too many turns in a row, it says to wait a moment; without a model that answers, that the assistant cannot answer now, with "Try again"; without a connection, the foot says so. A tool the account does not have, or that is not for the chat (downloading a file, creating an API key, opening the payment, entering a business), never runs. Without the word typed or with a "no", the change is not made and the model says so, without sending the person to confirm a card that is already closed; that "no" stands until the person writes again: if the model asks for the same change again, no other card and no other "Not done" come. Data the change does not take (a country ERPlora does not serve, a business type that is not of the list, a value outside its list) or a change that cannot be made (cancelling the plan of a business on Free, or of one another account pays for) never reach the card: they go back to the model, which corrects them within the same question, and the person confirms only once. A new business that cannot be created (the account already has its free business, belongs to ERPlora's staff or there is no Free plan) does not reach the card either: the model says why and, if it is the free business, to change the plan of the one it has (HUBS-F01). Where nothing is sold (the account opened from the installed app), neither the Store nor its plan changes are offered. Past twenty rounds of tools in a single question, as many as the Hub's assistant allows, it stops: it is a brake against loops, not an allowance.
Involved: ASSISTANT-F12, ASSISTANT-F14, ASSISTANT-F15, ASSISTANT-F16, ASSISTANT-F17, ASSISTANT-F19, ASSISTANT-F23, ASSISTANT-F26, ASSISTANT-F29, ACCOUNTS-F21, HUBS-F01, HUBS-F09, BILLING-F01, BILLING-F11, BILLING-F13

### ASSISTANT-F26 Count an account's messages with the panel's assistant
Status: done
Actor: the person with an account at erplora.com
Screen: none
Steps:
1. Each account has 30 messages a month with the panel's assistant, whatever businesses it has and whatever their plans; each business's allowance is apart, its plan's in its Hub (see ASSISTANT-F18).
2. Each message the person writes spends one when the turn starts, before calling the model; the return with the results of the tools the model asked for spends no other.
3. If the turn does not answer anything (the provider fails, the person cuts), the message goes back to the month it was taken from.
4. The panel asks how much is left (how many were used, out of how many and when they come back); the close of each turn brings the same figures. The allowance comes back on day 1 of each month at 00:00 UTC.
5. If the person asks the panel's assistant how many messages they have left with it or whether a plan gives more, it reads them with its tool and answers with those figures: they are the account's and no plan raises them; the messages each plan includes are those of the assistant inside each business.
In: the session's account.
Out: the message taken or given back and what was spent in the account's month (`assistant.message.claimed`, `assistant.message.released`, `assistant.usage.recorded`, with the account).
If it fails: with no free messages, the turn is refused with the allowance spent and the date they come back; there is no plan to go up nor loose packs. An account never spends its businesses' messages, nor a business its account's; deleting the account deletes its rows.
Involved: ASSISTANT-F18, ASSISTANT-F24, ASSISTANT-F25, ASSISTANT-F29

### ASSISTANT-F27 Search the documentation from the panel
Status: done
Actor: the person with an account at erplora.com
Screen: none
Steps:
1. The person asks the panel's assistant how something is done in ERPlora or what a plan includes ("How do I invite someone to my business?", "What does the Starter plan include?").
2. The assistant always has the documentation search at hand, next to the account's list of businesses, and uses it for questions about how something is done, also inside a business ("how do I add a product?"), before sending the person to the business's assistant. In the account opened from the app it does not use it for what is of the Store (see ASSISTANT-F25).
3. erplora.com searches erplora.com's public help, the documentation of each app of the Hub that is in the store, of its platform (what it always brings, with no app switched on: the Home, Apps, people, System, Settings, the way in with an account, PIN or badge, and the bell), the user part of the panel's manuals (the account, the businesses, billing, the store and the website) and the plans on sale with their prices and what each one includes. In the account opened from the app it does not search the plans nor the manuals of billing, the store and the web.
4. It searches by the words of the question, also in their other forms ("invito" finds "Invitar"), and returns up to 8 excerpts (12 at most, even if the model asks for more), first those that share more words with the question or have them in their headings, in the person's language; if fewer than three in their language answer it, the English ones join after them. Each excerpt carries the headings it is under, and a task is called as in the public documentation, by its title and never by its code.
5. The model answers with what those excerpts say and cites them by their headings; a price or what a plan includes always comes from the plans on sale, never from memory. If it finds nothing, it searches again with other words that say the same.
6. The documentation brings itself up to date every day at 06:50 UTC: a change in the help, in a manual, in an app's documentation or in a plan reaches the assistant with the next run, and the ERPlora team can launch it by hand to bring it forward.
In: the question (up to 500 characters) and how many excerpts the model wants.
Out: the excerpts with their headings, their text, their language and how much they resemble the question; nothing of the question is kept. It needs no provider and spends no messages.
If it fails: an account without the permission to ask the assistant does not search; a question without any word that says something ("and that?") finds nothing; while the documentation has not been indexed, it finds nothing and the model says it does not know instead of making it up.
Involved: ASSISTANT-F25, APPS-F02, HUBS-F05, PUBLIC-F15

### ASSISTANT-F28 Search the documentation from the Hub
Status: done
Actor: the Hub's assistant of a business
Screen: none
Steps:
1. A person of the business asks the Hub's assistant how something is done in ERPlora, what an option means or what a plan includes ("How do I open the cash register?", "What does the Starter plan include?").
2. The Hub does not keep the documentation: it sends erplora.com the question, the business (or the demo) and the person's language.
3. erplora.com searches, as for the panel's assistant (see ASSISTANT-F27), the same documentation: erplora.com's public help, the documentation of each app of the Hub and of its platform, the user part of the panel's manuals and the plans on sale with their prices.
4. It searches by the words of the question, also in their other forms, and returns up to 8 excerpts (12 at most, even if more are asked for), first those that share more words with the question or have them in their headings, in the person's language; if fewer than three in their language answer it, the English ones join after them. Each excerpt says where it comes from and under which headings, with each task by its title and never by its code.
5. The Hub's assistant answers only with what those excerpts say and cites where they come from; if there is none, it says the documentation does not cover it instead of making it up.
In: the business or the demo, the question (up to 500 characters), the language (English or Spanish) and how many excerpts it wants.
Out: the excerpts with their source, where they come from, their headings, their text, their language and how much they resemble the question; nothing of the question is kept. It needs no provider and spends no message of the allowance.
If it fails: with too many searches in a row from the same business, to wait a moment; a call that is not signed, from a business erplora.com does not know or from one that is not active is refused as at any door of the Hub; while the documentation has not been indexed, it finds nothing and the assistant says the documentation does not cover it.
Involved: ASSISTANT-F11, ASSISTANT-F16, ASSISTANT-F27

### ASSISTANT-F29 Email an account that its messages with the panel's assistant are running out
Status: done
Actor: the person with an account at erplora.com
Screen: none
Steps:
1. On spending the message that leaves them at 80 % of the month, the 24th of 30, the same point from which the panel's footer says it (ASSISTANT-F25), erplora.com sends an email to their account's address and in their language: "You have 6 of 30 messages left with the assistant this month.", when they come back ("They renew on December 1.") and a link to the panel.
2. On spending the last one, the 30th of 30, it sends another: "You have used all 30 messages with the assistant this month.", when they come back, "Each business has its own assistant, with its own messages: open the business to keep asking there." and the link to the panel. Neither offers a plan up nor buying messages, because they do not exist (ASSISTANT-F26).
3. Each email goes out only once per account and month, even if two turns at once reach the same point. A message given back (ASSISTANT-F26, step 3) neither cancels the notice already sent nor makes it repeat on reaching that point again. With the next month's allowance they can go out again.
In: the message taken from the account (ASSISTANT-F26), and the person's email and language.
Out: the email, and the mark that it went out in the account's month (`assistant.usage.warned`, with the account and the figures).
If it fails: an email that does not go out does not stop the turn: it stays in the log and is tried again with the next message the person writes that month, with the figures of that moment, also if they have none left; with the allowance spent only the "You have used" one goes out, never the "You have left" one. A business's allowance (ASSISTANT-F18) and a demo's do not send this email. It cannot be turned off in Preferences: they are two emails a month at most, with no advertising (see ACCOUNTS-F23).
Involved: ASSISTANT-F25, ASSISTANT-F26, ACCOUNTS-F23

### ASSISTANT-F30 Answer a turn whose tools the person's browser runs
Status: done
Actor: the Hub's assistant of a business
Screen: none
Steps:
1. The person writes to the Hub's assistant in the mode through the API; the Hub sends erplora.com the conversation, the index of the business's operations, the instructions and the browser's tools.
2. erplora.com puts the index before the instructions, which end with the person's language, and answers live as in ASSISTANT-F12: with the same model and its fallback, the same tools of erplora.com and the same notices.
3. If the model asks for tools of the browser, the turn ends there with a continuation pass: the browser runs them with the person's session, and the return with their results and that pass spends no other message.
4. On the last round of a request the Hub offers no tools, and the model answers.
5. What was spent stays in a row of the month of its own, with the mode "API", and comes out of the same allowance of the plan as the business's other turns.
In: the business, the conversation, the index of its operations, the instructions, the browser's tools and, when answering some tools, their continuation pass.
Out: the same as in ASSISTANT-F12, with the mode in what is counted and in the log of each call to the model.
If it fails: the same as in ASSISTANT-F12 and ASSISTANT-F15; a new request without tools, or an index, instructions or tools over their limit, is refused without spending a message.
Involved: ASSISTANT-F11, ASSISTANT-F12, ASSISTANT-F14, ASSISTANT-F15, ASSISTANT-F16, ASSISTANT-F17, ASSISTANT-F18, ASSISTANT-F23, ASSISTANT-F24

### ASSISTANT-F31 Answer a turn of a business's agent
Status: done
Actor: the agent of a business's Hub, which works with nobody in front
Screen: none
Steps:
1. The Hub sends erplora.com, through the agent's door (apart from the assistant's), the conversation it keeps, the agent's instructions, its tools and the reasoning it asks for: "normal" or "deep".
2. Before calling anything, erplora.com checks that the business has agent replies in its plan (ASSISTANT-F32), prepares the conversation as for the assistant (the same size limits) and looks up the agent's model and its fallback (ASSISTANT-F05).
3. It takes the reply from the agent's allowance (two if it is deep) and calls the model, which always reasons, with the effort the staff chose for that level (ASSISTANT-F05; to start with, the middle one in "normal" and the high one in "deep"). Only OpenAI's models that reason through the Responses API take the effort; if the fallback of another provider answers, it just reasons, and the reply counts as the one asked for.
4. The agent is offered none of erplora.com's tools (its answer is kept in the Hub, so it never searches the web).
5. It returns at once the answer, or the tools the Hub has to run with a continuation pass of the agent's own; the return with their results and that pass spends no other reply. Each return brings what was spent and the replies left.
6. What was spent stays in the agent's rows of that month ("Agent" in ASSISTANT-F24), never in the assistant's.
In: the business, the conversation, the instructions, the agent's tools, "normal" or "deep" and, answering some tools, their continuation pass.
Out: the answer or the tools with their pass, what was spent and the replies left (`assistant.agent_reply.claimed`; what was spent, `assistant.usage.recorded`).
If it fails: a business whose plan has no agent replies, or a demo, is refused with its own reason ("the business has no agent", apart from the spent allowance) without calling the model; with no free replies, with the allowance spent, how many were used and out of how many; a deep one that does not fit in what is left too; with no agent model chosen, or no key in its providers, it is refused even if the assistant has its own; a reasoning that is neither "normal" nor "deep", or a conversation that does not meet the contract, is refused saying which field fails. If the provider fails before answering, a gateway error with its reason and whether it is worth retrying, and the reply goes back to the allowance. A pass of the assistant is not valid for the agent nor the agent's for the assistant: that turn spends a reply. The signature, the method, the size, the business and the pace are checked as at every door (ASSISTANT-F11, ASSISTANT-F16), with its own limit of calls.
Involved: ASSISTANT-F05, ASSISTANT-F11, ASSISTANT-F16, ASSISTANT-F24, ASSISTANT-F32

### ASSISTANT-F32 Count the replies of each business's agent
Status: done
Actor: the agent of a business's Hub
Screen: none
Steps:
1. The allowance is that of the plan the business has now ("AI agent replies a month", HUBS-F41) or, if it bought a capacity level with more, the level's (BILLING-F46); 0 means it has no agent. ERPlora's own business, with no plan, has 2,000 a month, fixed. A demo has no agent.
2. A reply is answering a customer's message or an event of the business: it is taken when the turn starts, before calling the model; a deep one takes two. The returns that bring the results of its tools with their pass take none. If it does not fit in what is left, nothing is taken.
3. If the turn does not manage to answer anything (the provider fails), what was taken goes back to the month it was taken in.
4. These replies do not spend the assistant's messages, and the assistant's messages do not spend these replies.
5. The Hub asks, through the agent's door, how many were used, out of how many and when they come back; the close of each agent turn brings the same figures. The allowance comes back on day 1 of each month at 00:00 UTC.
In: the business, its plan and the level it bought.
Out: the replies taken or given back in the month (`assistant.agent_reply.claimed`, `assistant.agent_reply.released`).
If it fails: with no free replies, the agent's turn is refused with the allowance spent and, except in ERPlora's own business, the offer of a plan up; loose replies are not sold.
Involved: ASSISTANT-F18, ASSISTANT-F24, ASSISTANT-F31, HUBS-F41
