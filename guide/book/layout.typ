#let blue = rgb("#06314a")
#let ink = rgb("#152d3b")
#let red = rgb("#982e22")
#let gold = rgb("#e9a534")
#let light = rgb("#f6f4ed")
#let linecolor = rgb("#d4c3a9")
#let sans = ("Avenir Next", "Helvetica Neue")
#let mono = ("Menlo", "STIX Two Math")
#let serif = ("Charter", "STIX Two Text", "STIX Two Math")
#let rule() = line(length: 100%, stroke: .65pt + linecolor)
#let tag(t) = text(font: sans, size: 8.4pt, weight: "bold", tracking: 1.05pt, t)
#let moon(n) = box(width:n, height:n, baseline:12%)[#circle(radius:n/2, fill:gold)]
#set document(title: "BLean", author: "Alexy Khrabrov", description: "Building a Lean proof checker in Blood")
#set page(width: 7.5in, height: 11.25in, margin:(x:56pt, top:62pt, bottom:62pt))
#set text(font:serif, size:11.75pt, lang:"en", fill:ink)
#set par(leading:.52em, spacing:.87em, justify:false)
#set enum(spacing:5pt)
#set list(spacing:5pt)
#show link: set text(fill:rgb("#075d77"))
#show raw: set text(font:mono, size:9.3pt, fill:blue)
#show raw.where(block:true): it => block(
  width:100%, inset:(x:10pt,y:8.5pt), fill:light,
  stroke:(left:2pt + gold), breakable:it.text.split("\n").len() > 26,
)[
  #set par(leading:.35em, spacing:0pt)
  #show raw: set text(font:mono, size:8.85pt)
  #it
]
#show quote.where(block:true): it => block(
  width:100%, fill:light, stroke:(left:2pt+red), inset:12pt, it.body)
#show heading: set text(font:sans, weight:"bold", fill:blue)
#show heading.where(level:1): it => {
  pagebreak(weak:true)
  block(sticky:true, width:100%)[
    #v(6pt)
    #moon(11pt) #h(3pt)
    #text(fill:red)[#tag([BLEAN  /  FIELD NOTES])]
    #v(2pt)
    #set par(leading:.33em)
    #text(size:23pt, weight:"bold", font:sans, fill:blue, it.body)
    #v(3pt)
    #rule()
  ]
}
#show heading.where(level:2): set text(size:15.4pt, fill:red)
#show heading.where(level:3): set text(size:12.5pt)
#show figure.caption: set text(font:sans, fill:blue, size:9.7pt)
#show figure.caption: set par(leading:.35em, justify:false)
#set table(inset:(x:5pt,y:5.5pt), stroke:none, fill:(x,y) => if y==0 { blue } else if calc.odd(y) { light } else { white })
#show table: set text(font:sans,size:9.8pt)
#show table: set par(leading:.34em)
#show table.cell.where(y:0): set text(fill:white, weight:"bold")
#show table: it => {
  show raw: set text(size:8.7pt)
  it
}
#align(left)[
  #v(36pt)
  #block(width:100%,inset:(x:24pt,y:27pt),fill:blue)[
    #set text(font:sans,fill:white)
    #moon(14pt) #h(5pt) #text(fill:gold)[#tag("FIRST PAIR PRESS  /  PROGRAMMING")]
    #v(26pt)
    #text(size:50pt, weight:"bold")[$title$]
    #v(4pt)
    #text(size:18.5pt, weight:"medium")[$subtitle$]
    #v(13pt)
  ]
  #v(17pt)
  #link("https://chiefscientist.org/")[#text(size:20pt,font:sans,weight:"bold")[$for(author)$$author$$endfor$]]
  #v(5pt)
  #text(size:11.5pt)[With Astra in OpenAI Codex and Claude Opus and Fable]
  #v(1fr)
  #text(fill:red)[#tag("TRANSYLVANIA EDITION  /  DECEMBER 2026")]
  #v(6pt)
  #rule()
  #v(9pt)
  #text(font:sans, weight:"bold")[$firstpair-publisher$] #h(6pt)
  #link("$firstpair-publisher-url$".replace("\\/", "/"))[firstpair.press]
  #v(6pt)
  Version $firstpair-version$ \
  Book source #text(font:mono, size:9pt)[$firstpair-commit$]
  #v(22pt)
]
#pagebreak()
#set page(
  header: [
    #set text(fill:blue)
    #moon(8.4pt) #h(2pt) #tag("BLEAN") #h(1fr) #tag("A PROOF CHECKER IN BLOOD")
    #v(-4pt)
    #rule()
  ],
  footer: [
    #rule()
    #v(-4pt)
    #set text(font:sans, size:9pt, fill:blue)
    #link("https://github.com/querygraph/blean")[querygraph / blean]
    #h(1fr)
    #context counter(page).display("1")
  ],
)
#{
  set text(size:10.9pt)
  set par(leading:.42em, spacing:.54em)
  show outline.entry.where(level:1): set text(font:sans, weight:"bold",fill:blue)
  outline(depth:1)
}
$body$
