import speech_recognition as sr
import numpy as np
import asyncio
import tempfile
import pygame
import os
import edge_tts
import ollama
import datetime
import webbrowser
import customtkinter as ctk
from threading import Thread, Lock
import time

# --------------------------
# Configurations
# --------------------------
WAKE_WORD = "nova"
MAX_MEMOIRE = 15
mic_lock = Lock()  # protection pour le micro

# --------------------------
# Conversations multi-historiques
# --------------------------
conversations = {}
current_conversation = "Conversation 1"

def ajouter_historique(role, texte):
    global current_conversation
    if current_conversation not in conversations:
        conversations[current_conversation] = []
    conversations[current_conversation].append((role, texte))
    if len(conversations[current_conversation]) > MAX_MEMOIRE:
        conversations[current_conversation].pop(0)

def get_historique():
    return conversations.get(current_conversation, [])

def changer_conversation(titre):
    global current_conversation
    current_conversation = titre
    afficher_nova()

def nouvelle_conversation():
    global current_conversation
    idx = len(conversations) + 1
    titre = f"Conversation {idx}"
    conversations[titre] = []
    current_conversation = titre
    afficher_conversations()
    afficher_nova()

# --------------------------
# Edge TTS
# --------------------------
async def parler_edge(texte):
    voix = "fr-FR-DeniseNeural"
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as f:
        fichier = f.name
    tts = edge_tts.Communicate(text=texte, voice=voix)
    await tts.save(fichier)
    pygame.mixer.init()
    try:
        pygame.mixer.music.load(fichier)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            time.sleep(0.05)
    finally:
        pygame.mixer.quit()
    os.remove(fichier)

def parler(texte):
    micro_indicator.start_animation()
    ajouter_historique("Nova", texte)
    afficher_nova()
    asyncio.run(parler_edge(texte))
    micro_indicator.stop_animation()

# --------------------------
# IA Ollama
# --------------------------
def afficher_reflexion(actif: bool):
    if actif:
        reflexion_label.configure(text="Nova réfléchit... 💭")
    else:
        reflexion_label.configure(text="")

def demander_ia(question):
    afficher_reflexion(True)
    messages = [
        {
            "role": "system",
            "content": (
                "Tu es Nova, un assistant vocal français. "
                "Tu es poli, drôle et clair. Réponds naturellement. "
                "Ne fais jamais de phrases trop longues, max 3 phrases. "
                "Parle avec empathie et humour."
            )
        }
    ] + [{"role":"user" if role=="Toi" else "assistant","content":txt} for role,txt in get_historique()]
    messages.append({"role":"user","content":question})
    response = ollama.chat(model="llama3", messages=messages)
    reponse = response["message"]["content"]
    afficher_reflexion(False)
    ajouter_historique("Nova", reponse)
    return reponse

# --------------------------
# Commandes
# --------------------------
def executer_commande(commande):
    if "heure" in commande:
        heure = datetime.datetime.now().strftime("%H:%M")
        parler(f"Il est {heure}")
    elif "google" in commande:
        parler("Que dois-je chercher ?")
        vraie_commande = ecouter_phrase()
        webbrowser.open(f"https://www.google.com/search?q={vraie_commande}")
    elif "stop" in commande:
        parler("À bientôt !")
        app.destroy()
    else:
        reponse = demander_ia(commande)
        parler(reponse)

# --------------------------
# Micro à l'écoute
# --------------------------
r = sr.Recognizer()
mic = sr.Microphone()

def ecouter_phrase():
    with mic_lock:  # verrou pour éviter double accès
        with mic as source:
            r.adjust_for_ambient_noise(source)
            audio = r.listen(source, phrase_time_limit=10)
    try:
        return r.recognize_google(audio, language="fr-FR").lower()
    except:
        parler("Je n'ai pas compris.")
        return ""

# --------------------------
# Mode toujours à l'écoute
# --------------------------
def ecoute_continue():
    while True:
        try:
            with mic_lock:
                with mic as source:
                    r.adjust_for_ambient_noise(source, duration=0.5)
                    audio = r.listen(source, phrase_time_limit=5)
            texte = r.recognize_google(audio, language="fr-FR").lower()
            if WAKE_WORD in texte:
                parler("Oui ? Je t'écoute…")
                vraie_commande = ecouter_phrase()
                ajouter_historique("Toi", vraie_commande)
                afficher_nova()
                executer_commande(vraie_commande)
        except Exception:
            continue

# --------------------------
# GUI CustomTkinter
# --------------------------
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

app = ctk.CTk()
app.title("Nova - Assistant Vocal Futuriste")
app.geometry("950x650")

main_frame = ctk.CTkFrame(app)
main_frame.pack(fill="both", expand=True, padx=10, pady=10)

# --- Chat log ---
chat_frame = ctk.CTkFrame(main_frame)
chat_frame.pack(side="left", fill="both", expand=True, padx=(0,5))

reflexion_label = ctk.CTkLabel(chat_frame, text="", font=("Helvetica", 12))
reflexion_label.pack(pady=(0,5))

scrollbar = ctk.CTkScrollbar(chat_frame)
scrollbar.pack(side="right", fill="y")

chat_log = ctk.CTkTextbox(chat_frame, state="disabled", wrap="word", yscrollcommand=scrollbar.set, font=("Helvetica", 12))
chat_log.pack(fill="both", expand=True)
scrollbar.configure(command=chat_log.yview)

# --- Boutons ---
btn_frame = ctk.CTkFrame(chat_frame)
btn_frame.pack(pady=5)

btn_mic = ctk.CTkButton(btn_frame, text="🎤 Parler", width=120, command=lambda: Thread(target=interaction).start())
btn_stop = ctk.CTkButton(btn_frame, text="⏹ Stop", width=120, command=app.destroy)
btn_reset = ctk.CTkButton(btn_frame, text="♻ Nouvelle conversation", width=150, command=nouvelle_conversation)

btn_mic.pack(side="left", padx=5)
btn_stop.pack(side="left", padx=5)
btn_reset.pack(side="left", padx=5)

# --- Liste des conversations ---
list_frame = ctk.CTkScrollableFrame(main_frame, width=220)
list_frame.pack(side="right", fill="y", padx=(5,0), pady=5)

def afficher_conversations():
    for widget in list_frame.winfo_children():
        widget.destroy()
    for titre in conversations.keys():
        btn = ctk.CTkButton(list_frame, text=titre, width=200, command=lambda t=titre: changer_conversation(t))
        btn.pack(pady=2, padx=5)

# --- Chat log et conversations ---
def afficher_nova():
    chat_log.configure(state="normal")
    chat_log.delete(1.0, ctk.END)
    for role, txt in get_historique():
        color = "#FFB74D" if role=="Nova" else "#E0E0E0"
        chat_log.insert(ctk.END, f"{role}: {txt}\n\n")
        chat_log.tag_add(role, "1.0", ctk.END)
        chat_log.tag_config(role, foreground=color)
    chat_log.see(ctk.END)
    chat_log.configure(state="disabled")
    afficher_conversations()

# --- Micro animé ---
class MicroIndicator(ctk.CTkLabel):
    def __init__(self, master):
        super().__init__(master, text="🎤", font=("Helvetica", 24))
        self.pack(pady=5)
        self.animating = False

    def start_animation(self):
        if self.animating:  # évite double animation
            return
        self.animating = True
        self._animate()

    def _animate(self):
        if not self.animating: 
            self.configure(fg_color="transparent")
            return
        self.configure(fg_color="#FF5722" if int(time.time()*2)%2==0 else "#FFC107")
        app.after(300, self._animate)

    def stop_animation(self):
        self.animating = False
        self.configure(fg_color="transparent")  # corrige fg_color=None

micro_indicator = MicroIndicator(btn_frame)

# --- Interaction bouton mic ---
def interaction():
    vraie_commande = ecouter_phrase()
    if vraie_commande:
        ajouter_historique("Toi", vraie_commande)
        afficher_nova()
        executer_commande(vraie_commande)

# --------------------------
# Lancement
# --------------------------
nouvelle_conversation()
Thread(target=lambda: parler("Salut ! Je suis Nova, ton assistant vocal futuriste. Comment puis-je t'aider ?")).start()
Thread(target=ecoute_continue, daemon=True).start()  # écoute toujours active
app.mainloop()