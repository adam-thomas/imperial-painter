from pathlib import Path

from django.template.loader import render_to_string
from django.test import SimpleTestCase, TestCase
from lxml import html
from openpyxl import Workbook

from painter.importers.import_cards import CardImporter
from painter.importers.import_laundry import CardImporter as LaundryImporter
from painter.models import Card


class CardImporterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        example = Path(__file__).with_name("example_cards.xlsx")
        CardImporter("_test", [example]).run_import()

    def test_imports_one_record_per_template_across_both_sheets(self):
        self.assertEqual(
            list(Card.objects.values_list("name", "template_name", "quantity")),
            [
                ("A Great Card", "base", 2),
                ("A Great Card", "base", 2),
                ("An Even Better Card", "base", 1),
                ("A Superlative Card", "alternate", 9),
            ],
        )
        self.assertEqual(Card.objects.first().data, {
            "attribute": "4",
            "long_text": ["This should be spread across", "multiple lines."],
        })

    def test_prints_the_requested_copies_across_two_pages(self):
        markup = render_to_string("painter/_core/card_display.html", {
            "generator_key": "_test",
            "object_list": Card.objects.all(),
        })
        pages = html.fromstring(markup).find_class("spoiler")
        self.assertEqual([len(page.find_class("card-cell")) for page in pages], [9, 5])
        self.assertInHTML("<h1>A Great Card</h1>", markup, count=4)
        self.assertInHTML("<h3>Alternate Template</h3>", markup, count=9)
        self.assertInHTML("<b>HTML markup</b>", markup, count=1)


class LaundryImporterTests(SimpleTestCase):
    def test_character_sheet_with_skills_and_an_optional_spell(self):
        sheet = Workbook().active
        sheet["A1"], sheet["A2"] = "Name", "Alex"
        sheet["F1"], sheet["F2"] = "Occupation", "Analyst"
        sheet["E4"], sheet["F4"] = "Derived Stat", "Value"
        sheet["E5"], sheet["F5"] = "Damage Bonus", 25
        sheet["A16"], sheet["B16"] = "Skill", "Total"
        sheet.append(["Knowledge"])
        sheet.append(["  History", 19])
        sheet.append(["  Speciality 1", 10])
        sheet["K1"] = "Spell"

        importer = LaundryImporter("laundry", [])
        [character] = importer.convert_to_python(sheet)
        self.assertEqual(character["derived_stats"]["damage_bonus"]["value"], "+1d4")
        self.assertEqual(character["skills"], [
            {"name": "Knowledge (History)", "value": "19"},
        ])
        cards = importer.convert_to_cards(character)
        self.assertEqual([card.template_name for card in cards], ["stats", "skills"])

        sheet["K2"] = "Light"
        [character] = importer.convert_to_python(sheet)
        cards = importer.convert_to_cards(character)
        self.assertEqual(
            [card.template_name for card in cards], ["stats", "skills", "spells"]
        )
        self.assertEqual(cards[-1].data["spells"], [{"spell": "Light"}])
