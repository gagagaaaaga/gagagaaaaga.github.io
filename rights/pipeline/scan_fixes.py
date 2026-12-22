"""Corrections for the scanned Statutes at Large.

The PDFs carry text that a scanner "read" from old printed pages, and it misread some
letters. Every entry here was found by checking the text for things that are not words
and then compared with the printed page. FIXES[document] is a list of
(printed page, what the scan says, what the page says); page None means every page.
build_corpus.py stops if an entry no longer matches anything, so stale ones get noticed.
"""

CRA, VRA, ADA = "civil-rights-act-1964", "voting-rights-act-1965", "ada-1990"

FIXES = {
    CRA: [
        (None, " hy ", " by "), (None, " bv ", " by "), (None, " m ", " in "), (247, " lor", " for"),
        (245, "court will he to", "court will lie to"), (249, "n the event the Commission", "in the event the Commission"),
        (268, "provision oi State", "provision of State"),
        (None, "Provided^", "Provided,"), (None, "however^", "however,"), (None, "further^", "further,"),
        (241, "Vnited", "United"), (241, "assembledy", "assembled,"),
        (242, "speqial", "special"), (242, "whora", "whom"), (242, "everj^", "every"),
        (243, "EELIEF", "RELIEF"), (243, "facilitv", "facility"), (243, "w^hich", "which"),
        (244, "discriniination", "discrimination"), (244, "SEC. 208.", "SEC. 203."),
        (245, "ITpon", "Upon"), (245, "jud^e", "judge"), (245, "chiei", "chief"),
        (245, "aetermme", "determine"), (245, "acting^", "acting"),
        (246, "ri^ht", "right"), (246, "DEFINrriONS", "DEFINITIONS"),
        (247, "oj)erated", "operated"), (247, "sha;ll", "shall"),
        (248, "LTnited", "United"), (248, "Qy) ^^^ AttoTuey", "(b) The Attorney"),
        (248, "directlyor", "directly or"), (248, "^^^ 'fj^g", "(c) The"),
        (249, "CIVIL EIGHTS", "CIVIL RIGHTS"),
        (250, "Or is domiciled", "or is domiciled"), (250, "ad.opted", "adopted"), (250, ".manner", "manner"),
        (251, "or RHJ other", "or any other"), (251, "is amende by", "is amended by"),
        (252, "any,subcommittee", "any subcommittee"), (252, "ru^'^s", "rules"),
        (253, "^ TITLE VII", "TITLE VII"),
        (255, "Eeporting", "Reporting"), (255, "Eico", "Rico"), (255, "resjpect", "respect"),
        (255, "segre^te", "segregate"),
        (256, "(^) ^^ shall", "(d) It shall"), (256, "^^^ Notwithstanding", "(e) Notwithstanding"),
        (256, "]:)osition", "position"),
        (257, "origin in any community. State", "origin in any community, State"),
        (257, "admmistration", "administration"), (257, "UNLAWFUIi", "UNLAWFUL"), (257, "q,ny", "any"),
        (260, "resnect", "respect"), (260, ";iust", "just"), (260, "T^pon", "Upon"),
        (261, "ITnited", "United"), (261, "to tiie", "to the"),
        (262, "assi^", "assign"), 
        (262, "liearing", "hearing"), (262, "detertnine", "determine"), (262, "(^) '^^®", "(b) The"),
        (263, "Commission.in", "Commission in"), (263, "Wliere", "Where"),
        (264, "Cbmmission", "Commission"), (264, "SEC. 710,", "SEC. 710."),
        (266, "aft'orded", "afforded"), (266, "invit/e", "invite"), (266, "wdll", "will"),
        (266, "])ursuant", "pursuant"),
        (267, "KELATIONS SEKVICE", "RELATIONS SERVICE"), (267, "j)rivate", "private"),
        (268, "disolwdience", "disobedience"),
    ],
    VRA: [
        (437, "enacted hy", "enacted by"),
        (None, "Provided^", "Provided,"),
        (437, "assembled^", "assembled,"), (437, ".guarantees", "guarantees"), (437, "ishall", "shall"),
        (438, "oflEicial", "official"), (438, "shaill", "shall"), (438, "Promded^", "Provided,"),
        (439, "eda:e", "edge"),
        (439, "iVny", "Any"),
        (440, "m.ade", "made"), (440, "7. (a) The examiners", "SEC. 7. (a) The examiners"),
        (440, "Stat©", "State"), (441, "suported", "supported"),
        (442, "gj,^, 20.", "SEC. 10."),
        (443, "hoioever^", "however,"), (443, "w^riting", "writing"), (443, "documeni:", "document"),
        (444, "ei^ht", "eight"), (444, "S|Ub-", "sub-"), (444, "Ibeen", "been"),
        (445, "Civil Eights", "Civil Rights"), (445, "Actof", "Act of"), (445, "1995). _ . ..", "1995)."),
        (445, "appi'opriate", "appropriate"),
        (446, "g^c. 18.", "SEC. 18."),
    ],
    ADA: [
        (None, "£is", "as"), (None, "£iny", "any"), (None, "£md", "and"),
        (None, "Eigainst", "against"), (None, "eigainst", "against"), (None, "Eigency", "agency"),
        (None, "Eilleged", "alleged"), (None, "illegEil", "illegal"), (None, "foUowing", "following"),
        (None, "progrsims", "programs"), (None, "shsill", "shall"), (None, "sigency", "agency"),
        (None, "parsigraph", "paragraph"), (None, "trsinsportation", "transportation"),
        (None, "individusil", "individual"), (None, "reeison", "reason"), (334, "resison", "reason"), (None, "lesise", "lease"),
        (None, "Chairmsm", "Chairman"), (None, "wheelchgiir", "wheelchair"), (None, "lcvel", "level"),
        (None, "levcl", "level"), (None, "tj^e", "type"), (None, "othenvise", "otherwise"),
        (None, "restrictiohs", "restrictions"), (None, "issuie", "issue"), (None, "(Jeneral", "General"),
        (None, "C!omm", "Comm"), (None, "II~PUBLIC", "II\u2014PUBLIC"), (None, "(li)", "(ii)"), (None, "0>)", "(b)"),
        (None, "0))", "(b)"), (None, "Ot>)", "(b)"), (None, "TITLE HI", "TITLE III"),
        # "loym", "ying" and capital "LI" are the letters this scan mixed up most
        (None, "plojnnen", "ploymen"), (None, "plojonen", "ploymen"), (None, "plo5anen", "ploymen"),
        (None, "jo5anen", "joymen"), (None, "jo5dng", "joying"), (None, "pan5dng", "panying"),
        (None, "3dng", "ying"), (None, "jdng", "ying"),
        (None, "ABIUTY", "ABILITY"), (None, "ACIUTIES", "ACILITIES"), (None, "SIBIUTY", "SIBILITY"), (None, "TIUZATION", "TILIZATION"),
        (None, "AuxiUARY", "AUXILIARY"), (None, "DiSABiUTY", "DISABILITY"), (None, "QuAUFiCATiON", "QUALIFICATION"),
        (None, "QUAUFIED", "QUALIFIED"), (None, "REUGIOUS", "RELIGIOUS"), (None, "PuBUC", "PUBLIC"),
        (None, "PUBUC", "PUBLIC"), (None, "PuBuc", "PUBLIC"), (None, "APPUCATION", "APPLICATION"),
        (None, "UGHT RAIL", "LIGHT RAIL"), (None, "CoMMUtER", "COMMUTER"), (None, "AccEssiBiUTY", "ACCESSIBILITY"),
        (None, "APPLiCABiUTY", "APPLICABILITY"), (None, "REUEF", "RELIEF"), (None, "GUIDEUNES", "GUIDELINES"),
        (None, "EUGIBLE", "ELIGIBLE"), (None, "TAUTIES", "TALITIES"), (None, "EXUAUTY", "EXUALITY"),
        # the numeral 3 read as 8 or 0, and other single characters
        (357, "80th day", "30th day"), (358, "806(", "306("), (372, "section 804", "section 304"), (359, "30203)", "302(b)"),
        (355, "clas9", "class"), (358, "\u2014Subparagraphs", "\u2014Subparagraphs (B)"),
        (344, "at least % of", "at least \u2154 of"), (369, "Act of 1984", "Act of 1934"), (346, ". tation.", "tation."),
        (364, "dXB)", "(1)(B)"), (370, "SEC. 504,", "SEC. 504."),
    ],
}

# Pieces of one word that the scan left on two lines, where both pieces are also words.
SPLIT_WORDS = {tuple(p.split("|")) for p in """
de|fined pos|session with|hold assert|ing govern|mental deter|mine reason|able exist|ing mean|ing com|mission
per|son non|compliance member|ship pro|cures com|posed pro|visions pro|grams per|formed differ|ent respond|ent
effectua|tion rea|son sub|division per|mission deter|mined herein|after con|sent pro|vision deter|mines prob|ability
writ|ing hear|ing hard|ship other|wise count|ing pre|conditions im|paired sub|stance para|graph sub|title
accord|ing submit|ted wheel|chairs inter|city wheel|chair co|operation mini|mum guide|lines under|take
govern|ing per|sons proceed|ing inter|state function|ally pro|gram intra|state consist|ent wilder|ness
rule|making para|graphs insert|ing remain|der
""".split()}
