# Can an app work as the cash register of a bar?

Yes: a cash register app on a tablet charges, prints the VeriFactu ticket, opens the drawer and balances the till at closing. What you need and what to check.

The short answer: yes. A tablet with a cash register app does what the old till did (charge, print the ticket, open the drawer and print the end-of-day report) and also keeps every sale so you can find it, reprint it or refund it. What changes is the law: for the Tax Agency, a till that prints tickets is an invoicing system, and it has to comply with VeriFactu.

This guide is written by the team that makes ERPlora, which has a cash register app. That is why we also tell you what it does not do.

## Does my cash register have to comply with VeriFactu?

If your bar has to issue tickets, yes. In its frequently asked questions, the Tax Agency says that whoever uses «una caja para registrar las ventas realizadas e imprimir para cada una de ellas lo que debería ser una factura simplificada» (a till to record the sales and print for each one what should be a simplified invoice) is subject to the regulation, and must comply «bien adaptando las cajas registradoras (si esto fuera posible), bien adquiriendo algún sistema informático de facturación (SIF) adaptado» (either by adapting the tills, if possible, or by acquiring an adapted invoicing system). After Royal Decree-law 43/2026, the deadline is before 6 October 2028.

If you are taxed under the simplified VAT scheme («módulos»), in general you do not have to issue invoices, and the same frequently asked questions explain when it still applies to you. Ask your accountant before you decide. The full rules are in our [VeriFactu guide](/en/guides/what-is-verifactu/).

## What does the app do that the till did?

- **Charging**: with [Sales & POS](/en/apps/sale/) you tap the products and charge in cash, by card or split across several methods. At the bar, a table's bill stays open while they drink.
- **The ticket**: [Printing](/en/apps/printing/) sends it to the network receipt printer, with its QR code.
- **The drawer**: if you connect it to the receipt printer, it opens by itself when you charge in cash; with a card it does not open, because there is nothing to put in it.
- **The end of the day**: with [Cash register](/en/apps/cash_register/) you open the shift with the float in the drawer, cash payments are recorded by themselves, you record cash in and out by hand (the change you bring, a payment to a supplier) and at closing you count the drawer by notes and coins. Cash register compares what there should be with what you counted, keeps the difference and prints the partial report (X) or the closing report (Z).

## And the record for the Tax Agency?

[VeriFactu](/en/apps/verifactu/) takes care of that: every ticket becomes its record, chained to the previous one, and is sent to the Tax Agency; what cannot go out at the moment waits in the queue and goes out by itself later. To send them for real, the business uploads its own digital certificate; until then, the app works against the Tax Agency's test environment. Our responsible declaration is public: [ERPlora's responsible declaration](/en/legal/declaracion-responsable/).

## What do I need besides the app?

- **A tablet or a computer**: ERPlora runs on Android tablets, on Windows computers and in the browser. The models that work are under [devices](/en/devices/).
- **A network receipt printer** and, if you want it to open by itself, a drawer connected to it.
- **Your bank's card terminal**. The app does not connect to the card terminal: you charge on it and confirm the payment on the screen.

## What if I have a bar counter and a terrace?

You can charge from several tablets at the same time; how many each plan includes is on the [pricing page](/en/pricing/), which is the one that counts. What you need to know is that Cash register keeps a single open shift for the whole bar: the cash from all the tablets goes into the same shift and is counted together. Two drawers, each with its own closing, open at the same time, are not possible yet.

## What does it not do?

- It does not connect to the card terminal.
- It does not open the drawer without a sale («no sale»): if you need to open it to give change, you open it by hand.
- It does not work in the Basque Country or Navarre, which have their own invoicing systems.

If you are looking for a free program to start with, read the guide to the [free bar POS](/en/guides/free-bar-pos-verifactu/); if yours is a fast food place, the one on [fast food software](/en/guides/fast-food-and-takeaway-software/). What ERPlora does for each type of place is on its pages for [bars](/en/industries/bar/) and [restaurants](/en/industries/restaurant/).

## How did we check it?

On the update date above we read the Tax Agency pages linked in the sources; the sentences in quotation marks are theirs. What we say about ERPlora comes from how each app works on that same date.

## Sources

- AEAT: [FAQ: scope, with cash registers](https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/preguntas-frecuentes/cuestiones-generales-ambitos-aplicacion.html), consulted on 31 December 2026.
- AEAT: [Information note on the new deadline](https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/nota-informativa-ampliacion-plazo-adaptacion-facturacion.html), consulted on 31 December 2026.
- AEAT: [FAQ: responsible declaration](https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/preguntas-frecuentes/certificacion-sistemas-informaticos-declaracion-responsable.html), consulted on 31 December 2026.

<!-- faq -->
## Frequently asked questions

### Can I keep my old cash register?

Only if its maker adapts it to VeriFactu and gives you its responsible declaration. Ask whoever sold it to you; if the answer is no, it is time to replace it with an adapted program.

### Does the app open the cash drawer?

Yes, if the drawer is connected to the receipt printer: it opens when you charge in cash, after the ticket is printed.

### Does it print the closing report (Z) like my current till?

Yes. When you close the shift, Cash register keeps what there should be, what you counted and the difference, and prints the closing report (Z); during the shift you can print the partial report (X).

### How many tablets can I use at the same time?

It depends on the plan. What each one includes is on the [pricing page](/en/pricing/).
