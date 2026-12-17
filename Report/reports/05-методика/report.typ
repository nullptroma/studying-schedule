#import "@preview/modern-g7-32:0.2.0": appendixes, gost
#import "meta.typ": meta
#import "../../includes/common.typ": pz-figure-caption-separator
#import "../../includes/pz-pagination.typ": pz_enable_pagination, pz_page_footer
#import "../../includes/title-page-prikladnaya-informatika.typ": pz-title-page

#set heading(numbering: "1.1.1.1")

#show: gost.with(
  ministry: "Министерство науки и высшего образования Российской Федерации",
  organization: (
    full: "Федеральное государственное автономное образовательное учреждение высшего образования «Южный федеральный университет»",
    short: "ЮФУ",
  ),
  about: "отчёте",
  subject: meta.subject,
  city: meta.city,
  year: int(meta.year),
  hide-title: true,
)

#set text(font: "Times New Roman")
#set page(footer: pz_page_footer)
#set figure.caption(separator: pz-figure-caption-separator)

#pz-title-page(meta)

#set outline(indent: 1.25cm / 2)
#outline()
#pagebreak(weak: true)
#pz_enable_pagination()

#include "обозначения.typ"
#include "введение.typ"
// body:begin
#include "проект.typ"
#include "глава-1.typ"
#include "глава-2.typ"
#include "глава-3.typ"
#include "глава-4.typ"
#include "глава-5.typ"
#include "глава-6.typ"
#include "глава-7.typ"
// body:end
#include "заключение.typ"
#include "источники.typ"

#show: appendixes
#include "приложение-а.typ"
