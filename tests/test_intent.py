import tempfile
import unittest
from pathlib import Path

from core.commands import parse
from core.intent import Memory, chat, interpret, teaching
from core.understand import polish, resolve, split
from services.ai import translate

SENTENCES = {
    "plus_fort": ["tu peux mettre plus fort s'il te plaît", "on n'entend rien", "monte un peu le volume",
                  "augmente le son"],
    "moins_fort": ["c'est trop fort", "baisse un peu la musique", "mets moins fort"],
    "muet": ["coupe la musique"],
    "lecture": ["arrête la musique", "mets la vidéo en pause", "relance la chanson", "lance la musique"],
    "suivant": ["change de musique", "passe la chanson"],
    "heure": ["t'as l'heure ?", "est-ce que tu peux me dire l'heure", "donne-moi l'heure"],
    "meteo": ["il va pleuvoir à Rouen ?", "fait-il froid aujourd'hui", "donne moi la météo"],
    "etat": ["mon pc rame", "il me reste combien de batterie"],
    "bilan": ["combien de temps j'ai passé sur mon pc"],
    "capture": ["prends une photo de mon écran"],
    "bureau": ["cache toutes les fenêtres"],
    "eteindre": ["éteins tout"],
    "rappel": ["fais-moi penser à sortir le chien dans 10 min", "préviens-moi à 18h de partir",
               "n'oublie pas de me réveiller dans 20 minutes"],
    "noter": ["n'oublie pas que j'ai rendez-vous mardi", "écris dans mes notes acheter du pain"],
    "discord_message": ["dis à Paul que j'arrive", "préviens Marie que je suis en retard"],
    "discord_aller": ["je veux parler à Paul", "ouvre la discussion avec Marie"],
    "discord_micro": ["mute-moi", "je veux plus qu'on m'entende"],
    "chercher": ["c'est quoi un trou noir", "je voudrais savoir la hauteur de la tour Eiffel",
                 "trouve des recettes de crêpes sur internet"],
    "ouvrir": ["va sur youtube", "j'ai envie de jouer à Minecraft", "démarre steam"],
    "fermer": ["arrête chrome"],
    "trouver": ["j'ai perdu mon fichier facture"],
    "venir": ["ramène-toi"], "aller": ["pousse-toi"], "rester": ["bouge pas"],
    "dormir": ["laisse-moi tranquille"], "repeter": ["qu'est-ce que tu as dit"],
}


class Intent(unittest.TestCase):
    def test_natural_sentences(self):
        for action, sentences in SENTENCES.items():
            for sentence in sentences:
                with self.subTest(sentence):
                    self.assertEqual(parse(resolve(polish(sentence))).action, action)

    def test_your_words_are_kept(self):
        self.assertEqual(interpret("dis à Paul que J'arrive à côté"), "envoie à Paul que J'arrive à côté")
        self.assertEqual(interpret("il va pleuvoir à Évreux"), "météo à Évreux")

    def test_does_not_act_when_it_should_not(self):
        for sentence in ("n'ouvre pas chrome", "ne coupe pas le son", "surtout n'éteins pas le pc",
                         "je ne veux pas que tu montes le son", "il fait rien ce truc",
                         "j'ai mangé une pomme"):
            with self.subTest(sentence):
                self.assertEqual(parse(resolve(polish(sentence))).action, "inconnu")

    def test_exact_orders_unchanged(self):
        for sentence in ("ouvre chrome", "monte le son", "ferme-toi", "note acheter du pain"):
            self.assertEqual(resolve(sentence), sentence)

    def test_chain(self):
        orders = split("démarre discord et mets plus fort")
        self.assertEqual([parse(o).action for o in orders], ["ouvrir", "plus_fort"])

    def test_learning(self):
        self.assertEqual(teaching("quand je dis mode nuit, fais baisse le son"),
                         ("mode nuit", "baisse le son"))
        path = Path(tempfile.mkdtemp()) / "a.json"
        Memory(path).learn("mode nuit", "baisse le son")
        memory = Memory(path)
        self.assertEqual(resolve("mode nuit s'il te plaît", memory), "baisse le son")
        self.assertIsNone(memory.recall("mode jour"))

    def test_chat(self):
        self.assertTrue(chat("salut Luxion"))
        self.assertTrue(chat("merci"))
        self.assertIsNone(chat("ouvre chrome"))

    def test_ai(self):
        def fake(path, payload=None, timeout=0):
            if path == "/api/tags":
                return {"models": [{"name": "m"}]}
            return {"message": {"content": '{"ordre": "monte le son"}'}}

        def absent(*a, **k):
            raise OSError

        self.assertEqual(translate("x", call=fake), "monte le son")
        self.assertEqual(translate("x", call=absent), "")


if __name__ == "__main__":
    unittest.main()
