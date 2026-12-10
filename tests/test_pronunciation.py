import unittest
import xml.etree.ElementTree as ET

from agent_voice.pronunciation import russian_ssml


class RussianPronunciationTests(unittest.TestCase):
    def test_source_words_in_text_and_tail_only(self):
        root = ET.fromstring(russian_ssml(
            '<speak>**GitHub**<prosody rate="slow">Git</prosody> CLI</speak>'
        ))
        self.assertEqual(root.text, "**гитхаб**")
        self.assertEqual(root[0].attrib, {"rate": "slow"})
        self.assertEqual(root[0].text, "гит")
        self.assertEqual(root[0].tail, " сиэлай")

    def test_unknown_names_and_drive_paths(self):
        text = ET.fromstring(russian_ssml(r"<speak>C:\Users\Desktop Which</speak>")).text
        self.assertEqual(text, "си юзерс десктоп вхич")

    def test_native_markup_preserved(self):
        ssml = '<speak>**Да**<break time="250ms"/> дальше.</speak>'
        self.assertEqual(russian_ssml(ssml), ssml)
