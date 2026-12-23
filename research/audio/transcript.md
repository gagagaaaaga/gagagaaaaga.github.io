# How your research buddy works: a spoken lesson

*Transcript of `how-research-buddy-works.mp3`, just under 7 minutes.*

Hi, and welcome. This research buddy reads several sources, compares them, and backs up every claim. In this lesson I'll show you how it was built. There are three parts: how it searches, how it checks its sources, and how the A I agent ties it all together. I'll explain each technical word as we reach it.

Let's start with the problem. If you ask a chatbot a question, it can answer from memory, and memory can be wrong. It can even make up a source that looks real. You could tell it, please cite your sources. But that's only a request. Nothing stops it from pointing at a page that never said that. So the big idea in this project is simple. The A I does the reading and writing, but it is never trusted to grade its own work. Ordinary Python code holds the evidence and enforces the rules.

Here is the whole journey of one question. The buddy searches the web. It opens pages and copies out exact quotes. It compares the sources and looks for disagreements. It drafts a report made of small claims, each one tied to quotes. Then every claim goes through a checkpoint. Only the claims that pass get printed.

Part one: the search integration. Integration just means connecting two systems so that they work together. Here, we connect our Python program to a web search engine. The program sends a search query to Claude with one tool switched on, the web search tool. The search runs, and the results come back as structured data, which means neatly labeled pieces: a title and a link for each result. The code collects those links from the search tool's own output, not from Claude's sentences. That matters, because a link Claude typed from memory could be invented. The code is in a file called L L M dot py.

A search result is only a title and a link, so next we have to read the page. That is the job of web dot py. It downloads the page, and it strips away menus, buttons, and hidden code, until only the readable text is left. It can read P D F files too. There is also a safety rule. The program refuses any link that points inside your home network, so a strange website can't trick it into talking to your router.

That page text gets saved, and it becomes our ground truth. Ground truth means the thing we trust and check everything else against. Claude reads the page and picks out up to eight quotes that help answer the question. But before a quote is saved, the code looks for those words in the page text. If even one word or number is different, the quote is thrown away. So a made up quote never gets into the evidence pile.

Part two: source verification. This is the part that has to be right, and it lives in a file called verify dot py. Verification means proving something, instead of assuming it. Every claim faces three checks.

Check one: is the quote real? The code looks it up again in the saved page. No A I is involved, so there's nothing to sweet talk.

Check two: do the numbers match? Say a claim says forty five minutes, but the quote says twenty five. The code catches that, because every number in a claim has to appear in a quote it cites.

Check three: does the quote actually prove the claim? This one needs an understanding of language, so we use Claude again, but as a judge. The judge is a separate call. It doesn't see your question, or who wrote the claim. It only sees the claim, the quotes, and the text around them. Its instructions are strict. Something can be true and still fail, if the quote doesn't prove it.

Here's an example. Suppose a page says, walking may help some people fall asleep faster. And the draft says, walking helps people sleep. That sounds close, but the word may is gone, and so are the words some people. The judge marks it as overstated. The claim then gets one chance to be rewritten so it matches the quote, and it goes through all three checks again. If it still fails, it's removed. And the report tells you what was removed, and why.

One more design choice. If the judge forgets to answer about a claim, that counts as a fail. Engineers call this failing closed. When in doubt, keep it out.

Conflicts between sources are handled with the same care. One step does nothing except compare the evidence and look for disagreements. Each side of a disagreement is checked just like any other claim. Then a referee step asks, is this a true conflict, or are the sources measuring different things? For example, one study might look at teenagers and another at adults. The report shows you both sides, instead of quietly picking a winner.

Part three: the A I agent. L L M stands for large language model. That's the kind of A I that Claude is. So what turns an L L M into an agent? A loop. A normal chatbot gets a question and gives one answer. An agent looks at the situation, chooses an action, sees what happened, and chooses again.

The loop is in a file called agent dot py. On every turn, Python shows Claude a notebook. It lists your question, the searches so far, the sources already read, and the links not opened yet. Claude picks one of three actions: search, read, or finish. Python carries it out, writes the result in the notebook, and goes around again. The notebook is the agent's memory.

Claude has freedom inside that loop, but the code sets the limits. It aims for at least five sources, and it can never read more than ten. It can use at most two pages from the same website, so one site can't dominate. It gets eight steps at most, so it can't run forever. If it can't find five readable sources in that time, the report warns you.

One last detail ties it together. The final report is put together by plain Python, in a file called report dot py. By then, no A I is writing anymore. That's why an unchecked claim can't slip in at the end.

Now, the honest limits. The checks prove that a source says something. They don't prove that the source is right. The judge is still an A I, so it can sometimes make a mistake. The short headings, the list of open questions, and the guesses about why sources disagree are the agent's own words, and the guesses are labeled that way. And some websites block programs, so the buddy can't read everything. That's why every sentence in the report opens up to show the exact words behind it, with a link to the page. For anything important, like your health or your money, click through and read it yourself.

So, to sum up. Search finds real links. Reading turns pages into exact quotes. The agent loop decides what to do next. And verification makes sure that what you read is what the sources really said. If you want to explore the code, start with verify dot py. It's the heart of the project. Happy researching!
