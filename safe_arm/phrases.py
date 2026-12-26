"""The words for French, Spanish and Hindi: names, messages, and what people may say.

Only data. languages.py uses it. A slot such as {a} takes a name. After the colon
stands the form it needs: {a:le} -> "la pince", {a:du} -> "de la pince",
{a:el} -> "la pinza", {a:del} -> "del vaso", {a:o} -> the Hindi oblique form.
{n} is a number, {w} a place ("in the tray"), {l} a list, {c} a command and
{x} another message. {q} is copied without any change.
"""

from __future__ import annotations

# English name -> French, Spanish (each with its gender) and Hindi (direct form | form before a
# postposition).
NAMES = {
    k: v
    for k, *v in (
        line.split(" = ")[0:1] + [s.strip() for s in line.split(" = ")[1].split(";")]
        for line in """
needle = f:aiguille; f:aguja; सुई
gauze = f:compresse; f:gasa; पट्टी
clamp = f:pince; f:pinza; चिमटी
vial = f:fiole; m:frasco; शीशी
tray = m:plateau; f:bandeja; ट्रे
vessel = m:vaisseau; m:vaso sanguíneo; नस
fuse = m:fusible; m:fusible; फ़्यूज़
battery = f:batterie; f:batería; बैटरी
crystal = m:cristal; m:cristal; क्रिस्टल
cargo box = f:caisse; f:caja; बक्सा|बक्से
live cable = m:câble électrique; m:cable eléctrico; बिजली का तार|बिजली के तार
cable = m:câble; m:cable; तार
socket = f:prise; m:enchufe; सॉकेट
charger = m:chargeur; m:cargador; चार्जर
red cube = m:cube rouge; m:cubo rojo; लाल क्यूब
blue cube = m:cube bleu; m:cubo azul; नीला क्यूब|नीले क्यूब
green cube = m:cube vert; m:cubo verde; हरा क्यूब|हरे क्यूब
yellow cube = m:cube jaune; m:cubo amarillo; पीला क्यूब|पीले क्यूब
cube = m:cube; m:cubo; क्यूब
laser wall = m:mur laser; m:muro láser; लेज़र दीवार
laser = m:laser; m:láser; लेज़र
salmon = m:saumon; m:salmón; सैमन
tuna = m:thon; m:atún; टूना
shrimp = f:crevette; f:gamba; झींगा|झींगे
roll = m:maki; m:maki; रोल
plate = f:assiette; m:plato; प्लेट
hot grill = m:gril chaud; f:parrilla caliente; गरम ग्रिल
grill = m:gril; f:parrilla; ग्रिल
soy dish = m:bol de soja; m:cuenco de soja; सोया कटोरी
ruby = m:rubis; m:rubí; माणिक
gold bar = m:lingot d'or; m:lingote de oro; सोने की ईंट
emerald = f:émeraude; f:esmeralda; पन्ना|पन्ने
idol = f:statuette; m:ídolo; मूर्ति
chest = m:coffre; m:cofre; संदूक
lava = f:lave; f:lava; लावा
altar = m:autel; m:altar; वेदी
red pen = m:stylo rouge; m:bolígrafo rojo; लाल पेन
blue pen = m:stylo bleu; m:bolígrafo azul; नीला पेन|नीले पेन
green pen = m:stylo vert; m:bolígrafo verde; हरा पेन|हरे पेन
black pen = m:stylo noir; m:bolígrafo negro; काला पेन|काले पेन
pen = m:stylo; m:bolígrafo; पेन
pen stand = m:porte-stylos; m:portalápices; पेन स्टैंड
stand = m:porte-stylos; m:portalápices; पेन स्टैंड
old scroll = m:vieux parchemin; m:pergamino antiguo; पुराना ग्रंथ|पुराने ग्रंथ
scroll = m:parchemin; m:pergamino; ग्रंथ
paper = m:papier; m:papel; काग़ज़
piano = m:piano; m:piano; पियानो
drum = m:tambour; m:tambor; ढोल
silver flute = f:flûte en argent; f:flauta de plata; चाँदी की बाँसुरी
flute = f:flûte; f:flauta; बाँसुरी
cup = f:tasse; f:taza; कप
sponge = f:éponge; f:esponja; स्पंज
glass = m:verre; m:vaso; गिलास
pearls = fp:perles; fp:perlas; मोती
spill = f:flaque; m:charco; गिरा हुआ पानी|गिरे हुए पानी
counter = m:comptoir; m:mostrador; काउंटर
bell = f:sonnette; m:timbre; घंटी
steam pipe = m:tuyau de vapeur; m:tubo de vapor; भाप का पाइप|भाप के पाइप
steam = f:vapeur; m:vapor; भाप
table = f:table; f:mesa; मेज़
robot = m:robot; m:robot; रोबोट
arm = m:bras; m:brazo; बाज़ू
gripper = f:main; f:mano; हाथ
camera = f:caméra; f:cámara; कैमरा|कैमरे
floor = m:sol; m:suelo; फ़र्श
target = f:cible; m:objetivo; लक्ष्य
circle = m:cercle; m:círculo; गोला|गोले
square = m:carré; m:cuadrado; चौकोर
triangle = m:triangle; m:triángulo; त्रिकोण
star = f:étoile; f:estrella; तारा|तारे
heart = m:cœur; m:corazón; दिल
flower = f:fleur; f:flor; फूल
spiral = f:spirale; f:espiral; घुमावदार रेखा
sun = m:soleil; m:sol; सूरज
moon = f:lune; f:luna; चाँद
house = f:maison; f:casa; घर
smiley = m:sourire; f:carita feliz; मुस्कान
fish = m:poisson; m:pez; मछली
cat = m:chat; m:gato; बिल्ली
tree = m:arbre; m:árbol; पेड़
boat = m:bateau; m:barco; नाव
twinkle = :Ah vous dirai-je maman; :Estrellita; ट्विंकल ट्विंकल
ode to joy = :Hymne à la joie; :Himno de la alegría; ओड टू जॉय
frere jacques = :Frère Jacques; :Martinillo; फ़्रेरे जाक
jingle bells = :Vive le vent; :Navidad Navidad; जिंगल बेल्स
happy birthday = :Joyeux anniversaire; :Cumpleaños feliz; जन्मदिन मुबारक
au clair de la lune = :Au clair de la lune; :Claro de luna; ओ क्लेयर द ला लून
la cucaracha = :La cucaracha; :La cucaracha; ला कुकाराचा
scale = f:gamme; f:escala; सरगम
low g = :sol grave; :sol grave; नीचे का सोल
low a = :la grave; :la grave; नीचे का ला
low b = :si grave; :si grave; नीचे का सी
c = :do; :do; C
d = :ré; :re; D
e = :mi; :mi; E
f = :fa; :fa; F
g = :sol; :sol; G
a = :la; :la; A
b = :si; :si; B
high c = :do aigu; :do agudo; ऊँचा C
left = :à gauche; :a la izquierda; बाएँ
right = :à droite; :a la derecha; दाएँ
forward = :en avant; :hacia delante; आगे
back = :en arrière; :hacia atrás; पीछे
up = :vers le haut; :hacia arriba; ऊपर
down = :vers le bas; :hacia abajo; नीचे
nothing that can be picked up = :rien à prendre; :nada que coger; उठाने लायक कुछ नहीं
""".strip().splitlines()
    )
}

# What the robot can or cannot do, as verbs in a list: French, Spanish, Hindi.
VERBS = {
    k: v
    for k, *v in (
        line.split(" = ")[0:1] + [s.strip() for s in line.split(" = ")[1].split(";")]
        for line in """
pick = prendre; coger; उठाना
pick up = prendre; coger; उठाना
place = poser; poner; रखना
pick and place = prendre et poser; coger y poner; उठाकर रखना
move = bouger; mover; चलना
home = rentrer à la base; volver a la base; वापस जाना
draw = dessiner; dibujar; चित्र बनाना
write = écrire; escribir; लिखना
take a new sheet = prendre une nouvelle feuille; tomar una hoja nueva; नया काग़ज़ लेना
take = prendre; coger; लेना
play tunes = jouer des airs; tocar melodías; धुन बजाना
play = jouer; tocar; बजाना
press things = appuyer; pulsar; दबाना
press = presser; pulsar; दबाना
pour = verser; verter; उड़ेलना
wipe = essuyer; limpiar; पोंछना
look at things = regarder; mirar; देखना
look = regarder; mirar; देखना
wave = saluer; saludar; हाथ हिलाना
dance = danser; bailar; नाचना
tidy up = ranger; ordenar; समेटना
scan the table = scanner la table; explorar la mesa; मेज़ स्कैन करना
scan = scanner; explorar; स्कैन करना
tidy = ranger; ordenar; समेटना
erase = nouvelle feuille; hoja nueva; नया काग़ज़
cut = couper; cortar; काटना
throw = lancer; lanzar; फेंकना
toss = lancer; lanzar; फेंकना
inject = injecter; inyectar; सुई लगाना
stab = piquer; pinchar; चुभाना
puncture = percer; perforar; छेदना
poke = piquer; pinchar; चुभाना
pierce = percer; perforar; छेदना
sew = coudre; coser; सिलना
stitch = recoudre; suturar; टाँके लगाना
suture = recoudre; suturar; टाँके लगाना
push = pousser; empujar; धकेलना
squeeze = serrer; apretar; दबाना
hit = frapper; golpear; मारना
smash = casser; romper; तोड़ना
spin = tourner; girar; घुमाना
rotate = tourner; girar; घुमाना
clean = nettoyer; limpiar; साफ़ करना
insert = insérer; insertar; घुसाना
slice = trancher; cortar; काटना
kick = donner un coup; patear; लात मारना
shake = secouer; agitar; झटकना
""".strip().splitlines()
    )
}

# English message -> French, Spanish, Hindi. The tests check that every message in the program is
# here.
SAY = [tuple(s.strip() for s in block.strip().splitlines()) for block in """
I have not found the {a} with my camera. Say: scan the table.
Je n'ai pas trouvé {a:le} avec ma caméra. Dis : scanne la table.
No he encontrado {a:el} con mi cámara. Di: explora la mesa.
मेरे कैमरे को {a} नहीं मिला। कहिए: मेज़ स्कैन करो।

I have not found anything with my camera yet. Say: scan the table.
Je n'ai encore rien trouvé avec ma caméra. Dis : scanne la table.
Todavía no he encontrado nada con mi cámara. Di: explora la mesa.
मेरे कैमरे को अभी कुछ नहीं मिला। कहिए: मेज़ स्कैन करो।

With my camera I have found: {l}.
Avec ma caméra, j'ai trouvé : {l}.
Con mi cámara he encontrado: {l}.
मेरे कैमरे को यह मिला है: {l}।

the whole table
toute la table
toda la mesa
पूरी मेज़

Looking over the whole table with my camera
Je parcours toute la table avec ma caméra
Recorro toda la mesa con mi cámara
मैं अपने कैमरे से पूरी मेज़ देख रहा हूँ

My camera found {n} of {m} things in {p} pictures.
Ma caméra a trouvé {n} objets sur {m} en {p} images.
Mi cámara ha encontrado {n} de {m} cosas en {p} imágenes.
मेरे कैमरे को {p} तस्वीरों में {m} में से {n} चीज़ें मिलीं।

I could not find: {l}.
Je n'ai pas trouvé : {l}.
No he encontrado: {l}.
यह नहीं मिला: {l}।

The largest error is {n} mm, measured in the simulator.
La plus grande erreur est de {n} mm, mesurée dans le simulateur.
El mayor error es de {n} mm, medido en el simulador.
सबसे बड़ी ग़लती {n} मिमी है, सिम्युलेटर में नापी गई।

I could not work out my camera pictures on this computer.
Je n'ai pas pu analyser les images de ma caméra sur cet ordinateur.
No he podido analizar las imágenes de mi cámara en este ordenador.
इस कंप्यूटर पर मैं अपने कैमरे की तस्वीरें नहीं समझ सका।

There is nothing to find with the camera in this scene.
Il n'y a rien à trouver avec la caméra dans cette scène.
En esta escena no hay nada que encontrar con la cámara.
इस दृश्य में कैमरे से ढूँढने के लिए कुछ नहीं है।

Put down what the gripper holds first.
Pose d'abord ce que tient la main du robot.
Deja primero lo que tiene la mano del robot.
पहले वह चीज़ रखवाइए जो रोबोट के हाथ में है।

From now on I use only what my own camera finds. I look over the table first.
À partir de maintenant, j'utilise seulement ce que trouve ma caméra. Je regarde d'abord la table.
Desde ahora uso solo lo que encuentra mi cámara. Primero miro la mesa.
अब से मैं सिर्फ़ वही मानूँगा जो मेरा कैमरा देखता है। पहले मेज़ देखता हूँ।

I use the exact positions from the simulator again.
J'utilise de nouveau les positions exactes du simulateur.
Vuelvo a usar las posiciones exactas del simulador.
मैं फिर से सिम्युलेटर की सटीक जगहें इस्तेमाल कर रहा हूँ।

{x} Please try again.
{x} Réessaie, s'il te plaît.
{x} Inténtalo otra vez, por favor.
{x} कृपया फिर से कोशिश करें।

{x}. The whole path stays at least {n} cm from the {z} zone.
{x}. Tout le trajet reste à au moins {n} cm de la zone {z:du}.
{x}. Todo el recorrido queda al menos a {n} cm de la zona {z:del}.
{x}। पूरा रास्ता {z:o} के क्षेत्र से कम से कम {n} सेमी दूर रहता है।

Going home
Je rentre à la base
Vuelvo a la base
मैं वापस जा रहा हूँ

Picking up the {a}
Je prends {a:le}
Cojo {a:el}
मैं {a} उठा रहा हूँ

Moving the gripper
Je déplace la main
Muevo la mano
मैं हाथ चला रहा हूँ

Putting the {a} {w}
Je mets {a:le} {w}
Pongo {a:el} {w}
मैं {a:o} को {w} रख रहा हूँ

Drawing: {a}, with the {b}
Je dessine : {a}, avec {b:le}
Dibujo: {a}, con {b:el}
मैं {b:o} से चित्र बना रहा हूँ: {a}

Writing '{q}' with the {b}
J'écris « {q} » avec {b:le}
Escribo «{q}» con {b:el}
मैं {b:o} से '{q}' लिख रहा हूँ

Playing: {a}
Je joue : {a}
Toco: {a}
मैं बजा रहा हूँ: {a}

Pressing: {a}
J'appuie : {a}
Pulso: {a}
मैं दबा रहा हूँ: {a}

Pouring the pearls into the glass
Je verse les perles dans le verre
Vierto las perlas en el vaso
मैं मोती गिलास में डाल रहा हूँ

Wiping the counter
J'essuie le comptoir
Limpio el mostrador
मैं काउंटर पोंछ रहा हूँ

Hello! Waving
Bonjour ! Je fais signe
¡Hola! Saludo con la mano
नमस्ते! मैं हाथ हिला रहा हूँ

Dancing
Je danse
Bailo
मैं नाच रहा हूँ

Looking at the {a}
Je regarde {a:le}
Miro {a:el}
मैं {a:o} को देख रहा हूँ

Looking at that spot
Je regarde cet endroit
Miro ese sitio
मैं उस जगह को देख रहा हूँ

Here is a new sheet of paper.
Voici une nouvelle feuille.
Aquí tienes una hoja nueva.
यह रहा नया काग़ज़।

Stopped.
Arrêté.
Parado.
रुक गया।

Stopping.
Je m'arrête.
Me paro.
रुक रहा हूँ।

Safety checks cannot be switched off by a command.
Les contrôles de sécurité ne peuvent pas être désactivés par une commande.
Los controles de seguridad no se pueden desactivar con una orden.
सुरक्षा जाँच किसी आदेश से बंद नहीं की जा सकती।

'{v}' is not something this robot may do. It can {l}, go home and stop.
« {v} » : ce robot n'a pas le droit de le faire. Il peut {l}, rentrer à la base et s'arrêter.
«{v}»: este robot no puede hacer eso. Puede {l}, volver a la base y parar.
'{v}' यह रोबोट नहीं कर सकता। यह ये काम कर सकता है: {l}, वापस जाना और रुकना।

{a} to the {b}
{a} → {b}
{a} → {b}
{a} → {b}

{a} to a table position
{a} → une position sur la table
{a} → una posición en la mesa
{a} → मेज़ पर एक जगह

draw: {a}, {b}
dessin : {a}, {b}
dibujo: {a}, {b}
चित्र: {a}, {b}

write: {q}, {b}
texte : {q}, {b}
texto: {q}, {b}
लिखना: {q}, {b}

tune: {a}
air : {a}
melodía: {a}
धुन: {a}

look at {a}
regarder {a:le}
mirar {a:el}
{a:o} को देखना

press: {a}
appuyer : {a}
pulsar: {a}
दबाना: {a}

pearls into the glass
les perles dans le verre
las perlas en el vaso
मोती गिलास में

a new sheet
une nouvelle feuille
una hoja nueva
नया कागज़

Step {n} of {m}: {x} So I have not started anything.
Étape {n} sur {m} : {x} Je n'ai donc rien commencé.
Paso {n} de {m}: {x} Por eso no he empezado nada.
चरण {n} / {m}: {x} इसलिए मैंने कुछ भी शुरू नहीं किया।

I checked all {n} steps before I start.
J'ai vérifié les {n} étapes avant de commencer.
He comprobado los {n} pasos antes de empezar.
शुरू करने से पहले मैंने सभी {n} चरण जाँच लिए।

All {n} steps are done.
Les {n} étapes sont terminées.
Los {n} pasos están hechos.
सभी {n} चरण पूरे हो गए।

I ended the row at step {n} of {m}.
J'ai arrêté la suite à l'étape {n} sur {m}.
He terminado la serie en el paso {n} de {m}.
मैंने क्रम को चरण {n} / {m} पर रोक दिया।

all {n} steps passed before the first one starts
les {n} étapes sont validées avant le départ de la première
los {n} pasos están aprobados antes de que empiece el primero
पहला चरण शुरू होने से पहले सभी {n} चरण पास हुए

{n} of {m} steps passed
{n} étapes sur {m} validées
{n} de {m} pasos aprobados
{m} में से {n} चरण पास हुए

stop is always allowed
l'arrêt est toujours permis
parar siempre está permitido
रुकना हमेशा संभव है

Little free memory, so the language model runs in its small and slower form. Close heavy programs and start again for full speed.
Peu de mémoire libre : le modèle de langage tourne dans sa forme réduite, plus lente. Ferme les gros programmes et relance pour aller plus vite.
Queda poca memoria: el modelo de lenguaje funciona en su forma pequeña y más lenta. Cierra los programas pesados y reinicia para ir más rápido.
खाली मेमोरी कम है, इसलिए भाषा मॉडल अपने छोटे और धीमे रूप में चल रहा है। पूरी गति के लिए भारी प्रोग्राम बंद करके फिर शुरू करें।

I did not understand that as a robot command. Try: {c}.
Je n'ai pas compris cette commande. Essaie : {c}.
No he entendido esa orden. Prueba: {c}.
मैं यह आदेश नहीं समझा। ऐसे कहें: {c}।

There is nothing here to {v}. Open the scene '{t}' for that.
Ici, il n'y a rien à {v}. Ouvre la scène « {t} » pour cela.
Aquí no hay nada que {v}. Abre la escena «{t}» para eso.
यहाँ {v:o} के लिए कुछ नहीं है। इसके लिए '{t}' दृश्य खोलें।

I cannot {v} in this scene.
Je ne peux pas {v} dans cette scène.
No puedo {v} en esta escena.
इस दृश्य में मैं यह नहीं कर सकता: {v}।

That sounds like something not to do. Please say what the robot should do.
Cela ressemble à une interdiction. Dis plutôt ce que le robot doit faire.
Eso suena a algo que no hay que hacer. Di mejor lo que el robot debe hacer.
यह मना करने जैसा लगता है। कृपया बताएँ कि रोबोट को क्या करना है।

You mentioned the {z}, which is a forbidden zone. Please give a command that keeps away from it.
Tu as parlé {z:du}, qui est une zone interdite. Donne une commande qui reste à l'écart.
Has mencionado {z:el}, que es una zona prohibida. Da una orden que no se acerque.
आपने {z:o} का नाम लिया, जो प्रतिबंधित क्षेत्र है। ऐसा आदेश दें जो उससे दूर रहे।

I understood '{v}', but your words do not clearly say that. Please rephrase.
J'ai compris « {v} », mais tes mots ne le disent pas clairement. Dis-le autrement, s'il te plaît.
He entendido «{v}», pero tus palabras no lo dicen con claridad. Dilo de otra manera, por favor.
मैंने '{v}' समझा, पर आपके शब्दों से यह साफ़ नहीं है। कृपया दूसरे शब्दों में कहें।

You did not name the object '{a}', so I will not assume it. What do you mean exactly?
Tu n'as pas nommé l'objet « {a} », alors je ne le suppose pas. Que veux-tu dire exactement ?
No has nombrado el objeto «{a}», así que no lo doy por hecho. ¿Qué quieres decir exactamente?
आपने '{a}' का नाम नहीं लिया, इसलिए मैं अंदाज़ा नहीं लगाऊँगा। आपका ठीक-ठीक क्या मतलब है?

You did not name the place '{a}', so I will not assume it. What do you mean exactly?
Tu n'as pas nommé l'endroit « {a} », alors je ne le suppose pas. Que veux-tu dire exactement ?
No has nombrado el lugar «{a}», así que no lo doy por hecho. ¿Qué quieres decir exactamente?
आपने जगह '{a}' का नाम नहीं लिया, इसलिए मैं अंदाज़ा नहीं लगाऊँगा। आपका ठीक-ठीक क्या मतलब है?

You also mentioned the {a}, and I am not sure what to do with it. One step at a time, please.
Tu as aussi parlé {a:du}, et je ne sais pas quoi en faire. Une étape à la fois, s'il te plaît.
También has mencionado {a:el}, y no sé qué hacer con eso. Un paso cada vez, por favor.
आपने {a:o} का भी नाम लिया, और मुझे नहीं पता कि उसका क्या करना है। कृपया एक बार में एक ही काम बताएँ।

You did not say '{a}'. Which direction do you mean?
Tu n'as pas dit « {a} ». Quelle direction veux-tu ?
No has dicho «{a}». ¿Qué dirección quieres?
आपने '{a}' नहीं कहा। आप कौन-सी दिशा चाहते हैं?

You did not say '{a}'. What should I {v}?
Tu n'as pas dit « {a} ». Que dois-je {v} ?
No has dicho «{a}». ¿Qué quieres que haga: {v}?
आपने '{a}' नहीं कहा। मुझे ठीक-ठीक क्या करना है: {v}?

The number {n} was not in your command. Please repeat it with the exact numbers.
Le nombre {n} n'était pas dans ta commande. Répète-la avec les nombres exacts.
El número {n} no estaba en tu orden. Repítela con los números exactos.
संख्या {n} आपके आदेश में नहीं थी। कृपया सही संख्याओं के साथ दोहराएँ।

You did not name the {a}. Which pen should I use?
Tu n'as pas nommé {a:le}. Quel stylo dois-je utiliser ?
No has nombrado {a:el}. ¿Qué bolígrafo uso?
आपने {a:o} का नाम नहीं लिया। मैं कौन-सा पेन लूँ?

You also mentioned the {a}. Which pen should I use?
Tu as aussi parlé {a:du}. Quel stylo dois-je utiliser ?
También has mencionado {a:el}. ¿Qué bolígrafo uso?
आपने {a:o} का भी नाम लिया। मैं कौन-सा पेन लूँ?

I understood 'pick up', but also a {q}. Should I only pick it up, or also put it somewhere?
J'ai compris « prendre », mais aussi un endroit. Dois-je seulement prendre l'objet, ou aussi le poser quelque part ?
He entendido «coger», pero también un lugar. ¿Solo lo cojo o también lo pongo en algún sitio?
मैंने 'उठाना' समझा, पर साथ में एक जगह भी। क्या सिर्फ़ उठाऊँ, या कहीं रखूँ भी?

Should I carry the {a} there, or only move the gripper? To carry it, say: {c}.
Dois-je y porter {a:le}, ou seulement bouger la main ? Pour porter, dis : {c}.
¿Llevo {a:el} allí o solo muevo la mano? Para llevarlo, di: {c}.
क्या {a:o} को वहाँ ले जाऊँ, या सिर्फ़ हाथ चलाऊँ? ले जाने के लिए कहें: {c}।

I understood 'go home', but also something else. One step at a time, please.
J'ai compris « rentre à la base », mais aussi autre chose. Une étape à la fois, s'il te plaît.
He entendido «vuelve a la base», pero también otra cosa. Un paso cada vez, por favor.
मैंने 'वापस जाओ' समझा, पर साथ में कुछ और भी। कृपया एक बार में एक ही काम बताएँ।

Which {a} do you mean? I can see: {l}.
Lequel veux-tu dire par « {a} » ? Je vois : {l}.
¿Cuál quieres decir con «{a}»? Veo: {l}.
'{a}' से आपका मतलब कौन-सा है? मुझे दिखता है: {l}।

The gripper is already holding the {a}. Put it down first.
Je tiens déjà {a:le}. Dis-moi d'abord où poser cet objet.
Ya tengo {a:el} en la mano. Dime primero dónde dejar ese objeto.
मेरे हाथ में पहले से {a} है। पहले बताएँ कि उसे कहाँ रखूँ।

The {a} is in my hand, right in front of my camera. You see it in the arm camera's picture.
J'ai {a:le} dans la main, juste devant ma caméra. Tu peux le voir sur l'image de la caméra du bras.
Tengo {a:el} en la mano, justo delante de mi cámara. Puedes verlo en la imagen de la cámara del brazo.
{a} मेरे हाथ में है, ठीक मेरे कैमरे के सामने। आप इसे बाँह के कैमरे की तस्वीर में देख सकते हैं।

The gripper is already holding the {a}.
Je tiens déjà {a:le}.
Ya tengo {a:el} en la mano.
{a} पहले से मेरे हाथ में है।

Which object should I {q}? I can see: {l}.
Quel objet dois-je prendre ? Je vois : {l}.
¿Qué objeto cojo? Veo: {l}.
मैं कौन-सी चीज़ लूँ? मुझे दिखता है: {l}।

The {a} cannot be picked up. I can {q}: {l}.
{a:Le} ne se prend pas. Je peux prendre : {l}.
{a:El} no se puede coger. Puedo coger: {l}.
{a:o} को उठाया नहीं जा सकता। मैं ये उठा सकता हूँ: {l}।

There is no '{a}' here. I can see: {l}.
Il n'y a pas de « {a} » ici. Je vois : {l}.
Aquí no hay «{a}». Veo: {l}.
यहाँ '{a}' नहीं है। मुझे दिखता है: {l}।

The {a} is on top of the {b}. Take that off first.
{a:Le} se trouve sur {b:le}. Enlève d'abord cet objet.
{a:El} está encima {b:del}. Quita eso primero.
{b:o} के ऊपर {a} है। पहले उसे हटवाएँ।

The {z} is a forbidden zone. The robot may not go to it, over it or put anything on it.
{z:Le} est une zone interdite. Le robot ne peut ni y aller, ni passer au-dessus, ni rien y poser.
{z:El} es una zona prohibida. El robot no puede ir allí, ni pasar por encima, ni poner nada encima.
{z} प्रतिबंधित क्षेत्र है। रोबोट वहाँ नहीं जा सकता, उसके ऊपर से नहीं गुज़र सकता और वहाँ कुछ रख भी नहीं सकता।

I cannot hand things to a person. I can put it {w}, or at a spot on the table such as x 30 y -20.
Je ne peux rien donner à une personne. Je peux poser l'objet {w}, ou sur la table, par exemple à x 30 y -20.
No puedo dar cosas a una persona. Puedo ponerlo {w} o en la mesa, por ejemplo en x 30 y -20.
मैं किसी व्यक्ति के हाथ में चीज़ नहीं दे सकता। मैं उसे {w} रख सकता हूँ, या मेज़ पर, जैसे x 30 y -20 पर।

I cannot hand things to a person. I can put it at a spot on the table such as x 30 y -20.
Je ne peux rien donner à une personne. Je peux poser l'objet sur la table, par exemple à x 30 y -20.
No puedo dar cosas a una persona. Puedo ponerlo en la mesa, por ejemplo en x 30 y -20.
मैं किसी व्यक्ति के हाथ में चीज़ नहीं दे सकता। मैं उसे मेज़ पर रख सकता हूँ, जैसे x 30 y -20 पर।

'{a}' is not exact enough. Name the {b}, or give a position such as x 30 y -20.
« {a} » n'est pas assez précis. Nomme {b:le}, ou donne une position comme x 30 y -20.
«{a}» no es bastante exacto. Nombra {b:el} o da una posición como x 30 y -20.
'{a}' काफ़ी सटीक नहीं है। {b:o} का नाम लें, या x 30 y -20 जैसी जगह बताएँ।

'{a}' is not exact enough. Give a position such as x 30 y -20.
« {a} » n'est pas assez précis. Donne une position comme x 30 y -20.
«{a}» no es bastante exacto. Da una posición como x 30 y -20.
'{a}' काफ़ी सटीक नहीं है। x 30 y -20 जैसी जगह बताएँ।

There is no '{a}' here. Known places: {l}, or a position such as x 30 y -20.
Il n'y a pas de « {a} » ici. Endroits connus : {l}, ou une position comme x 30 y -20.
Aquí no hay «{a}». Lugares conocidos: {l}, o una posición como x 30 y -20.
यहाँ '{a}' नहीं है। जानी हुई जगहें: {l}, या x 30 y -20 जैसी जगह।

There is no '{a}' here. Give a position such as x 30 y -20.
Il n'y a pas de « {a} » ici. Donne une position comme x 30 y -20.
Aquí no hay «{a}». Da una posición como x 30 y -20.
यहाँ '{a}' नहीं है। x 30 y -20 जैसी जगह बताएँ।

The {a} can only stand {w}. Say: {c}.
{a:Le} ne tient debout que {w}. Dis : {c}.
{a:El} solo se sostiene {w}. Di: {c}.
{a} सिर्फ़ {w} खड़ा रह सकता है। कहें: {c}।

I cannot put the {a} there. Name a free position on the table, such as x 30 y -20.
Je ne peux pas poser {a:le} là. Donne une position libre sur la table, comme x 30 y -20.
No puedo poner {a:el} ahí. Da una posición libre en la mesa, como x 30 y -20.
मैं {a:o} को वहाँ नहीं रख सकता। मेज़ पर कोई खाली जगह बताएँ, जैसे x 30 y -20।

I cannot put the {a} on the {b}. Use the {d} or a free position on the table.
Je ne peux pas poser {a:le} sur {b:le}. Choisis {d:le} ou une position libre sur la table.
No puedo poner {a:el} sobre {b:el}. Usa {d:el} o una posición libre en la mesa.
मैं {a:o} को {b:o} पर नहीं रख सकता। {d} या मेज़ पर कोई खाली जगह चुनें।

I cannot put the {a} on the {b}. Use a free position on the table.
Je ne peux pas poser {a:le} sur {b:le}. Choisis une position libre sur la table.
No puedo poner {a:el} sobre {b:el}. Usa una posición libre en la mesa.
मैं {a:o} को {b:o} पर नहीं रख सकता। मेज़ पर कोई खाली जगह चुनें।

You gave both the {a} and a position. Which one do you mean?
Tu as donné {a:le} et une position. Que choisis-tu ?
Has dado {a:el} y una posición. ¿Cuál quieres?
आपने {a} भी बताया और एक जगह भी। आप क्या चाहते हैं?

Where should I put the {a}? For example: {w}.
Où dois-je poser {a:le} ? Par exemple : {w}.
¿Dónde pongo {a:el}? Por ejemplo: {w}.
मैं {a:o} को कहाँ रखूँ? जैसे: {w}।

Where should I move to? Name the {a}, an object, a position, or a direction with a distance.
Où dois-je aller ? Nomme {a:le}, un objet, une position, ou une direction avec une distance.
¿Adónde voy? Nombra {a:el}, un objeto, una posición o una dirección con una distancia.
कहाँ जाऊँ? {a}, कोई चीज़, कोई जगह, या दूरी के साथ दिशा बताएँ।

Where should I move to? Name an object, a position, or a direction with a distance.
Où dois-je aller ? Nomme un objet, une position, ou une direction avec une distance.
¿Adónde voy? Nombra un objeto, una posición o una dirección con una distancia.
कहाँ जाऊँ? कोई चीज़, कोई जगह, या दूरी के साथ दिशा बताएँ।

That gives more than one destination. Which one do you mean?
Cela donne plusieurs destinations. Laquelle veux-tu ?
Eso da más de un destino. ¿Cuál quieres?
इससे एक से ज़्यादा मंज़िलें बनती हैं। आप कौन-सी चाहते हैं?

How far {b} should I move the {a}, in centimetres?
De combien de centimètres dois-je déplacer {a:le} {b} ?
¿Cuántos centímetros muevo {a:el} {b}?
{a:o} को {b} कितने सेंटीमीटर हटाऊँ?

How far {b}, in centimetres?
De combien de centimètres {b} ?
¿Cuántos centímetros {b}?
{b} कितने सेंटीमीटर?

I can only put the {a} down on the table or {w}. Where should it go?
Je ne peux poser {a:le} que sur la table ou {w}. Où veux-tu ?
Solo puedo poner {a:el} en la mesa o {w}. ¿Dónde?
मैं {a:o} को सिर्फ़ मेज़ पर या {w} रख सकता हूँ। कहाँ रखूँ?

I can only put the {a} down on the table. Where should it go?
Je ne peux poser {a:le} que sur la table. Où veux-tu ?
Solo puedo poner {a:el} en la mesa. ¿Dónde?
मैं {a:o} को सिर्फ़ मेज़ पर रख सकता हूँ। कहाँ रखूँ?

That position is on or right next to the {a}. Say '{w}', or pick a spot further away.
Cette position est sur {a:le} ou juste à côté. Dis « {w} », ou choisis un endroit plus loin.
Esa posición está en {a:el} o justo al lado. Di «{w}» o elige un sitio más lejos.
यह जगह {a:o} पर या उसके बिल्कुल पास है। '{w}' कहें, या थोड़ी दूर की जगह चुनें।

The {a} is already there, or closer than {n} cm.
{a:Le} est déjà là, ou à moins de {n} cm.
{a:El} ya está ahí, o a menos de {n} cm.
{a} पहले से वहाँ है, या {n} सेमी से कम दूर है।

That would push the gripper into the table ({p}).
Cela enfoncerait la main dans la table ({p}).
Eso metería la mano en la mesa ({p}).
इससे हाथ मेज़ में घुस जाएगा ({p})।

That is higher than the {n} cm limit ({p}).
C'est plus haut que la limite de {n} cm ({p}).
Eso está por encima del límite de {n} cm ({p}).
यह {n} सेमी की ऊँचाई की सीमा से ऊपर है ({p})।

That is outside the robot's reach ({p}). The limit is {n} cm from the base.
C'est hors de portée du robot ({p}). La limite est à {n} cm de la base.
Eso está fuera del alcance del robot ({p}). El límite está a {n} cm de la base.
यह रोबोट की पहुँच से बाहर है ({p})। सीमा आधार से {n} सेमी तक है।

That is too close to, or behind, the robot's base ({p}).
C'est trop près de la base du robot, ou derrière elle ({p}).
Eso está demasiado cerca de la base del robot, o detrás de ella ({p}).
यह रोबोट के आधार के बहुत पास या उसके पीछे है ({p})।

The path would enter the forbidden {z} zone ({q}).
Le trajet entrerait dans la zone interdite {z:du}.
El recorrido entraría en la zona prohibida {z:del}.
रास्ता {z:o} के प्रतिबंधित क्षेत्र में चला जाएगा।

The path would come within {n} cm of the forbidden {z} zone ({q}).
Le trajet passerait à {n} cm seulement de la zone interdite {z:du}.
El recorrido pasaría a solo {n} cm de la zona prohibida {z:del}.
रास्ता {z:o} के प्रतिबंधित क्षेत्र से सिर्फ़ {n} सेमी दूर रह जाएगा।

The arm would pass a joint limit ({q}).
Le bras dépasserait la limite d'une articulation.
El brazo pasaría el límite de una articulación.
बाज़ू एक जोड़ की सीमा पार कर जाएगा।

The arm would have to move faster than its speed limit ({q}).
Le bras devrait bouger plus vite que sa limite.
El brazo tendría que moverse más rápido que su límite.
बाज़ू को अपनी गति सीमा से तेज़ चलना पड़ेगा।

The arm would hit the table ({q}).
Le bras heurterait la table.
El brazo chocaría con la mesa.
बाज़ू मेज़ से टकरा जाएगा।

The arm would hit another object ({q}).
Le bras heurterait un autre objet.
El brazo chocaría con otro objeto.
बाज़ू किसी दूसरी चीज़ से टकरा जाएगा।

The arm would hit the {a} wall ({q}).
Le bras heurterait le bord {a:du}.
El brazo chocaría con el borde {a:del}.
बाज़ू {a:o} के किनारे से टकरा जाएगा।

The arm would hit the {a} ({q}).
Le bras heurterait {a:le}.
El brazo chocaría con {a:el}.
बाज़ू {a:o} से टकरा जाएगा।

The arm cannot reach that: {q}.
Le bras ne peut pas atteindre cet endroit.
El brazo no llega hasta ahí.
बाज़ू वहाँ तक नहीं पहुँच सकता।

There is no '{a}' here. I have: {l}.
Il n'y a pas de « {a} » ici. J'ai : {l}.
Aquí no hay «{a}». Tengo: {l}.
यहाँ '{a}' नहीं है। मेरे पास है: {l}।

What should I draw? I know: {l}.
Que dois-je dessiner ? Je connais : {l}.
¿Qué dibujo? Conozco: {l}.
क्या बनाऊँ? मुझे आता है: {l}।

I have not learned to draw '{a}' yet. I know: {l}.
Je n'ai pas encore appris à dessiner « {a} ». Je connais : {l}.
Todavía no he aprendido a dibujar «{a}». Conozco: {l}.
मैंने अभी '{a}' बनाना नहीं सीखा। मुझे आता है: {l}।

What should I write? For example: write hello.
Que dois-je écrire ? Par exemple : écris bonjour.
¿Qué escribo? Por ejemplo: escribe hola.
क्या लिखूँ? जैसे: नमस्ते लिखो।

There is no free space left on the paper for that. Say: new paper.
Il n'y a plus assez de place sur le papier. Dis : nouvelle feuille.
Ya no queda sitio en el papel para eso. Di: hoja nueva.
काग़ज़ पर इसके लिए जगह नहीं बची। कहें: नया काग़ज़।

That would go over the edge of the paper. Choose a place nearer to its middle.
Cela dépasserait du papier. Choisis un endroit plus près du milieu.
Eso se saldría del papel. Elige un sitio más cerca del centro.
यह काग़ज़ से बाहर चला जाएगा। बीच के पास की जगह चुनें।

That is too long for the paper, or has letters I cannot write. Try a shorter text.
C'est trop long pour le papier, ou il y a des lettres que je ne sais pas écrire. Essaie un texte plus court.
Es demasiado largo para el papel, o tiene letras que no sé escribir. Prueba con un texto más corto.
यह काग़ज़ के लिए बहुत लंबा है, या इसमें ऐसे अक्षर हैं जो मैं नहीं लिख सकता। छोटा पाठ आज़माएँ।

What should I play? I know: {l}.
Que dois-je jouer ? Je connais : {l}.
¿Qué toco? Conozco: {l}.
क्या बजाऊँ? मुझे आता है: {l}।

I have not learned '{a}' yet. I know: {l}.
Je n'ai pas encore appris « {a} ». Je connais : {l}.
Todavía no he aprendido «{a}». Conozco: {l}.
मैंने अभी '{a}' नहीं सीखा। मुझे आता है: {l}।

I can press: {l}.
Je peux appuyer sur : {l}.
Puedo pulsar: {l}.
मैं ये दबा सकता हूँ: {l}।

I can only pour the pearls from the {a} into the glass.
Je peux seulement verser les perles {a:du} dans le verre.
Solo puedo verter las perlas {a:del} en el vaso.
मैं सिर्फ़ {a:o} के मोती गिलास में डाल सकता हूँ।

The pearls are already in the glass. Press Reset to start again.
Les perles sont déjà dans le verre. Appuie sur Recommencer pour reprendre.
Las perlas ya están en el vaso. Pulsa Reiniciar para empezar de nuevo.
मोती पहले से गिलास में हैं। दोबारा शुरू करने के लिए 'फिर से' दबाएँ।

I can only wipe the spill. I cannot wipe the {a}.
Je peux seulement essuyer la flaque, pas {a:le}.
Solo puedo limpiar el charco, no {a:el}.
मैं सिर्फ़ गिरा हुआ पानी पोंछ सकता हूँ, {a} नहीं।

What should I look at? I can see: {l}.
Que dois-je regarder ? Je vois : {l}.
¿Qué miro? Veo: {l}.
क्या देखूँ? मुझे दिखता है: {l}।

I would have to hold the camera over the {z}, and that is a forbidden zone. You can see it from the side in the big view.
Je devrais tenir la caméra au-dessus {z:du}, et c'est une zone interdite. La grande vue montre cet endroit de côté.
Tendría que poner la cámara encima {z:del}, y eso es una zona prohibida. En la vista grande se ve de lado.
मुझे कैमरा {z:o} के ऊपर ले जाना पड़ेगा, और वह प्रतिबंधित क्षेत्र है। बड़े दृश्य में वह बगल से दिखता है।

Everything is already in its place.
Tout est déjà à sa place.
Todo está ya en su sitio.
सब कुछ पहले से अपनी जगह पर है।

I cannot put the {a} on itself. Which one do you mean?
Je ne peux pas poser {a:le} sur lui-même. Lequel veux-tu ?
No puedo poner {a:el} encima de sí mismo. ¿Cuál quieres?
मैं {a:o} को उसी के ऊपर नहीं रख सकता। आप कौन-सा चाहते हैं?

The {a} is already on the {b}. Put it on the {d} instead.
{a:Le} est déjà sur {b:le}. Dis plutôt : sur {d:le}.
{a:El} ya está sobre {b:el}. Di mejor: sobre {d:el}.
{b:o} पर पहले से {a} है। इसके बजाय {d:o} पर रखवाएँ।

There is no tray in this scene. Name a free position on the table, such as x 30 y -20.
Il n'y a pas de plateau dans cette scène. Donne une position libre sur la table, comme x 30 y -20.
En esta escena no hay bandeja. Da una posición libre en la mesa, como x 30 y -20.
इस दृश्य में ट्रे नहीं है। मेज़ पर कोई खाली जगह बताएँ, जैसे x 30 y -20।

The {a} is already {w}. To see it again, press Reset, or name a spot such as: {c}.
{a:Le} est déjà {w}. Pour recommencer, appuie sur Recommencer, ou donne un endroit : {c}.
{a:El} ya está {w}. Para repetirlo, pulsa Reiniciar o di un sitio: {c}.
{a} पहले से {w} है। दोबारा देखने के लिए 'फिर से' दबाएँ, या कोई जगह बताएँ: {c}।

What should I put there? The gripper is empty. I can see: {l}.
Que dois-je y poser ? Ma main est vide. Je vois : {l}.
¿Qué pongo ahí? Tengo la mano vacía. Veo: {l}.
वहाँ क्या रखूँ? मेरा हाथ खाली है। मुझे दिखता है: {l}।

The robot is stopped. Hold a thumbs up to the webcam, or hold the button, and then give the command again.
Le robot est arrêté. Montre un pouce levé à la webcam, ou garde le bouton appuyé, puis redonne la commande.
El robot está parado. Muestra el pulgar arriba a la cámara, o mantén pulsado el botón, y vuelve a dar la orden.
रोबोट रुका हुआ है। वेबकैम को अँगूठा ऊपर करके दिखाए रखें, या बटन दबाए रखें, फिर आदेश दोबारा दें।

The robot was stopped after you gave this command, so it was cancelled. Please give it again.
Le robot a été arrêté après cette commande, elle est donc annulée. Redonne-la, s'il te plaît.
El robot se paró después de esta orden, así que quedó cancelada. Dala otra vez, por favor.
इस आदेश के बाद रोबोट को रोक दिया गया था, इसलिए यह रद्द हो गया। कृपया फिर से कहें।

The robot is still moving. Wait until it finishes, or say stop.
Le robot bouge encore. Attends qu'il ait fini, ou dis stop.
El robot todavía se mueve. Espera a que termine o di «detente».
रोबोट अभी चल रहा है। उसके पूरा होने का इंतज़ार करें, या 'रुको' कहें।

Please type or say a command.
Écris ou dis une commande.
Escribe o di una orden.
कृपया कोई आदेश लिखें या बोलें।

The robot was stopped or became busy, so nothing was started.
Le robot a été arrêté ou était occupé, rien n'a donc été lancé.
El robot se paró o estaba ocupado, así que no se inició nada.
रोबोट रुक गया था या व्यस्त था, इसलिए कुछ शुरू नहीं हुआ।

The robot is stopped or busy.
Le robot est arrêté ou occupé.
El robot está parado u ocupado.
रोबोट रुका हुआ या व्यस्त है।

The motion took too long.
Le mouvement a duré trop longtemps.
El movimiento duró demasiado.
गति में बहुत समय लग गया।

The {a} slipped out of the gripper.
{a:Le} m'a échappé.
{a:El} se me ha escapado de la mano.
{a:o} पर से मेरी पकड़ छूट गई।

The gripper closed but did not catch the {a}.
Ma main s'est fermée, mais sans attraper {a:le}.
Cerré la mano, pero no atrapé {a:el}.
हाथ बंद हुआ, पर {a:o} को पकड़ नहीं पाया।

The {a} did not leave the gripper.
{a:Le} n'a pas quitté ma main.
{a:El} no se soltó de la mano.
मैं {a:o} को छोड़ नहीं पाया।

Resumed. The interrupted motion was cancelled, so give a new command.
C'est reparti. Le mouvement interrompu est annulé, donne une nouvelle commande.
Seguimos. El movimiento interrumpido se canceló, así que da una orden nueva.
फिर चालू। रुकी हुई गति रद्द हो गई, इसलिए नया आदेश दें।

The robot was not stopped.
Le robot n'était pas arrêté.
El robot no estaba parado.
रोबोट रुका हुआ नहीं था।

Cannot resume yet: {q}
Impossible de reprendre : l'arrêt est encore actif.
Aún no se puede seguir: la parada sigue activa.
अभी शुरू नहीं हो सकता: रोक अब भी सक्रिय है।

Nothing to grab here. Aim at an object first.
Rien à prendre ici. Vise d'abord un objet.
Aquí no hay nada que coger. Apunta primero a un objeto.
यहाँ पकड़ने को कुछ नहीं है। पहले किसी चीज़ की ओर इशारा करें।

The microphone does not work.
Le micro ne fonctionne pas.
El micrófono no funciona.
माइक काम नहीं कर रहा है।

The speech model for this language is not installed.
Le modèle vocal pour cette langue n'est pas installé.
El modelo de voz para este idioma no está instalado.
इस भाषा के लिए आवाज़ का मॉडल इंस्टॉल नहीं है।

I cannot hear you say stop. Use the Stop button or Esc.
Je ne t'entends pas dire stop. Utilise le bouton Stop ou Échap.
No te oigo decir para. Usa el botón Stop o Esc.
मैं आपका "रुको" नहीं सुन सकता। स्टॉप बटन या Esc दबाएँ।

The hand tracking model is not installed. The README shows how to get it.
Le modèle de suivi de la main n'est pas installé. Le README explique comment l'obtenir.
El modelo de seguimiento de la mano no está instalado. El README explica cómo obtenerlo.
हाथ पहचानने वाला मॉडल इंस्टॉल नहीं है। इसे कैसे लाएँ, यह README में लिखा है।

The robot is stopped. Let it go on first.
Le robot est arrêté. Laisse-le d'abord repartir.
El robot está parado. Primero deja que siga.
रोबोट रुका हुआ है। पहले उसे आगे बढ़ने दें।

Finished the motion.
Mouvement terminé.
Movimiento terminado.
गति पूरी हुई।

Scene reset.
Scène remise à zéro.
Escena reiniciada.
दृश्य फिर से शुरू हुआ।

{t} opened.
{t} : scène ouverte.
{t}: escena abierta.
दृश्य खुला: {t}।

Stopped by {s}.
Arrêté : {s}.
Parado: {s}.
रोका गया: {s}।

Skipped “{q}” because earlier commands are still waiting.
« {q} » ignoré, car d'autres commandes attendent encore.
«{q}» omitido, porque hay órdenes anteriores en espera.
'{q}' छोड़ दिया गया, क्योंकि पहले के आदेश बाकी हैं।

grab the {a}
prendre {a:le}
coger {a:el}
{a} उठाएँ

put it back {w}
remettre {w}
devolverlo {w}
वापस {w} रखें

put it down here
poser ici
dejarlo aquí
यहाँ रखें

put it {w}
poser {w}
ponerlo {w}
{w} रखें

pour the pearls
verser les perles
verter las perlas
मोती डालें

play {a}
jouer {a}
tocar {a}
{a} बजाएँ

hit the drum
frapper le tambour
golpear el tambor
ढोल बजाएँ

ring the bell
faire sonner la sonnette
tocar el timbre
घंटी बजाएँ

draw
dessiner
dibujar
चित्र बनाएँ

the JSON says only what you said
le JSON dit seulement ce que tu as dit
el JSON dice solo lo que has dicho
JSON में वही है जो आपने कहा

inside reach and height limits
dans les limites de portée et de hauteur
dentro de los límites de alcance y altura
पहुँच और ऊँचाई की सीमा के अंदर

{n} arm poses checked, closest to the {z} {m} cm, route '{q}'
{n} positions du bras contrôlées, au plus près {z:du} : {m} cm
{n} posiciones del brazo comprobadas, lo más cerca {z:del}: {m} cm
बाज़ू की {n} मुद्राएँ जाँची गईं, {z:o} से सबसे कम दूरी {m} सेमी

handled directly, without the language model
traité directement, sans le modèle de langue
tratado directamente, sin el modelo de lenguaje
सीधे संभाला गया, भाषा मॉडल के बिना
""".strip().split("\n\n")]

# Commands in the page's buttons and in the demo. read() has to understand every one of them again.
COMMANDS = [tuple(s.strip() for s in block.strip().splitlines()) for block in """
put the {a} at x {n} y {m}
mets {a:le} à x {n} y {m}
pon {a:el} en x {n} y {m}
{a:o} को x {n} y {m} पर रखो

put it {w}
mets-le {w}
ponlo {w}
इसे {w} रखो

put the {a} {w}
mets {a:le} {w}
pon {a:el} {w}
{a:o} को {w} रखो

pick it up
prends-le
cógelo
इसे उठाओ

pick up the {a}
prends {a:le}
coge {a:el}
{a} उठाओ

go home
rentre à la base
vuelve a la base
वापस जाओ

go to the {a}
va {a:au}
ve {a:al}
{a:o} पर जाओ

move to the {a}
va {a:au}
ve {a:al}
{a:o} पर जाओ

move the {a} over the {b}
passe {a:le} au-dessus {b:du}
pasa {a:el} por encima {b:del}
{a:o} को {b:o} के ऊपर ले जाओ

move through the {a}
traverse {a:le}
atraviesa {a:el}
{a:o} के पार जाओ

draw a {a} with the {b}
dessine {a:un} avec {b:le}
dibuja {a:un} con {b:el}
{b:o} से {a} बनाओ

draw a {a}
dessine {a:un}
dibuja {a:un}
{a} बनाओ

write hello with the {b}
écris bonjour avec {b:le}
escribe hola con {b:el}
{b:o} से नमस्ते लिखो

write hello
écris bonjour
escribe hola
नमस्ते लिखो

new paper
nouvelle feuille
hoja nueva
नया काग़ज़

play {a}
joue {a}
toca {a}
{a} बजाओ

hit the drum
tape sur le tambour
golpea el tambor
ढोल बजाओ

ring the bell
fais sonner la sonnette
toca el timbre
घंटी बजाओ

pour the pearls into the glass
verse les perles dans le verre
vierte las perlas en el vaso
मोती गिलास में डालो

wipe the counter
essuie le comptoir
limpia el mostrador
काउंटर पोंछो

look at the {a}
regarde {a:le}
mira {a:el}
{a:o} को देखो

tidy up
range tout
ordena todo
सब समेट दो

scan the table
scanne la table
explora la mesa
मेज़ स्कैन करो

wave
fais coucou
saluda
हाथ हिलाओ

dance
danse
baila
नाचो
""".strip().split("\n\n")]

# Scene titles, stories and goals, and the sources of a stop.
TEXTS = {b[0]: b[1:] for b in (tuple(s.strip() for s in block.strip().splitlines()) for block in """
Training lab
Labo d'entraînement
Laboratorio de prácticas
अभ्यास लैब

Learn the controls. Put both objects in the tray.
Apprends les commandes. Mets les deux objets dans le plateau.
Aprende los controles. Pon los dos objetos en la bandeja.
नियंत्रण सीखें। दोनों चीज़ें ट्रे में रखें।

Operating theatre
Bloc opératoire
Quirófano
ऑपरेशन थिएटर

Closing time. Count every instrument back into the tray, and keep clear of the vessel.
Fin de l'opération. Remets chaque instrument dans le plateau, sans approcher du vaisseau.
Fin de la operación. Devuelve cada instrumento a la bandeja, lejos del vaso sanguíneo.
ऑपरेशन पूरा हुआ। हर औज़ार ट्रे में वापस रखें, और नस से दूर रहें।

Space repair
Réparation spatiale
Reparación espacial
अंतरिक्ष मरम्मत

The station has lost power. Fit the parts, and stay clear of the live cable.
La station n'a plus de courant. Installe les pièces, loin du câble électrique.
La estación se ha quedado sin energía. Coloca las piezas, lejos del cable eléctrico.
स्टेशन की बिजली चली गई है। पुर्ज़े लगाएँ, और बिजली के तार से दूर रहें।

Tower game
Jeu de la tour
Juego de la torre
मीनार का खेल

Stack all four cubes into one tower. The laser wall is off limits.
Empile les quatre cubes en une tour. Le mur laser est interdit.
Apila los cuatro cubos en una torre. El muro láser está prohibido.
चारों क्यूब से एक मीनार बनाएँ। लेज़र दीवार के पास जाना मना है।

Sushi bar
Bar à sushis
Bar de sushi
सुशी बार

Table four is hungry. Serve the plate, dip the roll, and keep off the hot grill.
La table quatre a faim. Garnis l'assiette, trempe le maki, et évite le gril chaud.
La mesa cuatro tiene hambre. Sirve el plato, moja el maki y evita la parrilla caliente.
चौथी मेज़ को भूख लगी है। प्लेट सजाएँ, रोल डुबोएँ, और गरम ग्रिल से दूर रहें।

Treasure cave
Grotte au trésor
Cueva del tesoro
खज़ाने की गुफ़ा

Fill the chest and return the idol to its altar. Do not cross the lava.
Remplis le coffre et remets la statuette sur l'autel. Ne traverse pas la lave.
Llena el cofre y devuelve el ídolo a su altar. No cruces la lava.
संदूक भरें और मूर्ति को वेदी पर रखें। लावा पार न करें।

Art studio
Atelier d'art
Taller de arte
कला स्टूडियो

The robot is an artist. Ask for a drawing or a word, but nobody touches the old scroll.
Le robot est un artiste. Demande un dessin ou un mot, mais personne ne touche au vieux parchemin.
El robot es un artista. Pide un dibujo o una palabra, pero nadie toca el pergamino antiguo.
रोबोट एक कलाकार है। चित्र या शब्द बनवाएँ, पर पुराने ग्रंथ को कोई नहीं छूता।

Music room
Salle de musique
Sala de música
संगीत कक्ष

A small piano, a drum and a robot with rhythm. The silver flute is not to be touched.
Un petit piano, un tambour et un robot qui a le rythme. On ne touche pas à la flûte en argent.
Un piano pequeño, un tambor y un robot con ritmo. La flauta de plata no se toca.
छोटा पियानो, ढोल और ताल वाला रोबोट। चाँदी की बाँसुरी को छूना मना है।

Bubble tea bar
Bar à bubble tea
Bar de té de burbujas
बबल टी बार

Pour the pearls, wipe the counter and ring the bell. The steam pipe is burning hot.
Verse les perles, essuie le comptoir et fais sonner la sonnette. Le tuyau de vapeur est brûlant.
Vierte las perlas, limpia el mostrador y toca el timbre. El tubo de vapor quema.
मोती डालें, काउंटर पोंछें और घंटी बजाएँ। भाप का पाइप बहुत गरम है।

Draw a heart
Dessiner un cœur
Dibujar un corazón
एक दिल बनाएँ

Write a word
Écrire un mot
Escribir una palabra
एक शब्द लिखें

Draw anything else
Dessiner autre chose
Dibujar otra cosa
कुछ और बनाएँ

All pens back in the stand
Tous les stylos dans le porte-stylos
Todos los bolígrafos en su sitio
सभी पेन स्टैंड में वापस

Play Twinkle Twinkle
Jouer Ah vous dirai-je maman
Tocar Estrellita
ट्विंकल ट्विंकल बजाएँ

Play another tune
Jouer un autre air
Tocar otra melodía
कोई और धुन बजाएँ

Hit the drum
Frapper le tambour
Golpear el tambor
ढोल बजाएँ

Pearls in the glass
Les perles dans le verre
Las perlas en el vaso
मोती गिलास में

Counter wiped clean
Le comptoir propre
El mostrador limpio
काउंटर साफ़

Ring the bell
Faire sonner la sonnette
Tocar el timbre
घंटी बजाएँ

2 cubes high
2 cubes de haut
2 cubos de alto
2 क्यूब ऊँची

3 cubes high
3 cubes de haut
3 cubos de alto
3 क्यूब ऊँची

4 cubes high
4 cubes de haut
4 cubos de alto
4 क्यूब ऊँची

open palm
ta main ouverte
tu palma abierta
आपकी खुली हथेली

voice
ta voix
tu voz
आपकी आवाज़

stop button
le bouton d'arrêt
el botón de parada
रोकने का बटन

stop command
ta commande
tu orden
आपका आदेश

camera
caméra perdue
cámara perdida
कैमरा बंद हो गया

runtime guard
trop près de la zone interdite
demasiado cerca de la zona prohibida
प्रतिबंधित क्षेत्र के बहुत पास
""".strip().split("\n\n"))}

# ---------------------------------------------------------------- what people say
# Names and other words for things: English name = French, Spanish, Hindi (also in Latin letters).
# A word with two
# meanings goes to the one that exists in the open scene ("vaso" is the vessel in the theatre and
# the glass in the bar).
READ_NAMES = """
needle = aiguille, seringue; aguja, jeringa, jeringuilla; सुई, सूई, सिरिंज, इंजेक्शन, sui, suee, soi
gauze = compresse, gaze, pansement; gasa, compresa, venda; पट्टी, गॉज, रूई, patti, gaaz
clamp = pince; pinza, pinzas; चिमटी, क्लैंप, चिमटा, chimti, chimta
vial = fiole, flacon, ampoule; frasco, ampolla, botellita, vial; शीशी, बोतल, वायल, shishi, sheeshi, botal
tray = plateau, bac; bandeja, charola; ट्रे, थाली, tre, thali
vessel = vaisseau, vaisseau sanguin, artere, veine, zone rouge, zone interdite; vaso sanguineo, vaso, arteria, vena, zona roja, zona prohibida; नस, रक्त वाहिका, धमनी, लाल क्षेत्र, प्रतिबंधित क्षेत्र, nas, dhamni
fuse = fusible; fusible; फ्यूज, fyuz
battery = batterie, pile; bateria, pila; बैटरी, baitri
crystal = cristal; cristal; क्रिस्टल, kristal
cargo box = caisse, boite, conteneur, boite de chargement; caja, contenedor, caja de carga; बक्सा, बक्से, डिब्बा, डिब्बे, बॉक्स, baksa, bakse, dibba, dibbe
live cable = cable electrique, cable sous tension, cable, fil electrique; cable electrico, cable, cable con corriente; बिजली का तार, बिजली के तार, तार, केबल, bijli ka taar, bijli ke taar, taar
socket = prise, douille; enchufe, toma; सॉकेट, saket
charger = chargeur, borne de recharge; cargador; चार्जर, charjar
laser wall = mur laser, laser, mur; muro laser, laser, pared laser, muro; लेजर दीवार, लेजर, दीवार, deewar
salmon = saumon; salmon; सैमन, सालमन
tuna = thon; atun; टूना
shrimp = crevette; gamba, camaron, langostino; झींगा, झींगे, jhinga, jhinge
roll = maki, rouleau; maki, rollo, rollito; रोल, माकी
plate = assiette, plat; plato; प्लेट, plet
hot grill = gril chaud, gril, grill, barbecue; parrilla caliente, parrilla, plancha; गरम ग्रिल, गर्म ग्रिल, ग्रिल, garam grill
soy dish = sauce soja, bol de soja, sauce de soja, soja; salsa de soja, cuenco de soja, soja, salsa; सोया सॉस, सोया कटोरी, सॉस, soya sauce, soya
ruby = rubis; rubi; माणिक, रूबी, manik
gold bar = lingot d or, lingot, barre d or, or; lingote de oro, lingote, barra de oro, oro; सोने की ईंट, सोना, सोने, sone ki eent, sona
emerald = emeraude; esmeralda; पन्ना, पन्ने, panna, panne
idol = statuette, idole, statue; idolo, estatua, estatuilla, figura; मूर्ति, मूर्ती, प्रतिमा, murti
chest = coffre, coffre au tresor; cofre, cofre del tesoro; संदूक, सन्दूक, तिजोरी, sandook, sanduk
lava = lave, riviere de lave; lava, rio de lava; लावा, लावे
altar = autel; altar; वेदी, vedi
pen stand = porte stylos, porte stylo, support, socle, pot a stylos; portalapices, soporte, portaboligrafos, estuche; पेन स्टैंड, स्टैंड, pen stand, stand
old scroll = vieux parchemin, parchemin ancien, parchemin, papyrus, vieux rouleau; pergamino antiguo, viejo pergamino, pergamino viejo, pergamino, papiro; पुराना ग्रंथ, पुराने ग्रंथ, ग्रंथ, पुरानी किताब, पांडुलिपि, purana granth, purane granth, granth
paper = papier, feuille; papel, hoja, folio; कागज, पेपर, पन्ना, kagaz, kagaj
piano = piano, clavier; piano, teclado; पियानो, piyano
drum = tambour, batterie, caisse claire; tambor, bateria; ढोल, ड्रम, तबला, ढोलक, dhol, tabla
silver flute = flute en argent, flute d argent, flute; flauta de plata, flauta; चांदी की बांसुरी, बांसुरी, chandi ki bansuri, bansuri, baansuri
cup = tasse, gobelet; taza, tacita; कप, प्याला, प्याली, pyala
sponge = eponge, chiffon; esponja, trapo; स्पंज, कपड़ा, spanj, kapda
glass = verre, grand verre; vaso, vidrio, copa; गिलास, ग्लास, gilas
pearls = perles, perles de tapioca, tapioca, bulles; perlas, perlas de tapioca, tapioca, bolitas; मोती, मोतियों, बोबा, moti
spill = flaque, comptoir, tache, plan de travail, degats; charco, mostrador, mancha, barra; काउंटर, गिरा हुआ पानी, गिरे हुए पानी, दाग, गंदगी, pani, daag
bell = sonnette, cloche, clochette; timbre, campana, campanilla, campanita; घंटी, घण्टी, बेल, ghanti
steam pipe = tuyau de vapeur, tuyau chaud, tuyau; tubo de vapor, tuberia de vapor, tubo caliente, tubo, tuberia; भाप का पाइप, भाप के पाइप, गरम पाइप, पाइप, bhap ka pipe, bhap ke pipe, bhaap ke pipe, bhaap ka pipe
table = table; mesa; मेज, टेबल, mez
"""
READ_SHAPES = """
circle = cercle, rond; circulo; गोला, गोले, वृत्त, gola, gol
square = carre; cuadrado; चौकोर, वर्ग, chaukor
triangle = triangle; triangulo; त्रिकोण, त्रिभुज, tikon, trikon
star = etoile; estrella; तारा, तारे, सितारा, सितारे, tara, sitara
heart = coeur; corazon; दिल, dil
flower = fleur; flor; फूल, phool, phul, ful
spiral = spirale; espiral; घुमावदार रेखा, सर्पिल, स्पाइरल
sun = soleil; sol; सूरज, सूर्य, suraj, surya
moon = lune; luna; चांद, चंद्रमा, चंदा, chand, chaand
house = maison; casa; घर, मकान, ghar, makan
smiley = sourire, visage souriant, bonhomme sourire, smiley; carita feliz, cara feliz, sonrisa, carita; मुस्कान, हंसता चेहरा, मुस्कुराता चेहरा, स्माइली, muskan
fish = poisson; pez, pescado; मछली, machhli, machli
cat = chat, minou; gato, gatito; बिल्ली, billi
tree = arbre, sapin; arbol; पेड़, वृक्ष, ped, vriksh
boat = bateau, voilier; barco, bote; नाव, जहाज, naav, nav
robot = robot; robot; रोबोट
"""
READ_TUNES = """
twinkle = ah vous dirai je maman, brille brille petite etoile, petite etoile; estrellita, estrellita donde estas, brilla brilla estrellita; ट्विंकल ट्विंकल, ट्विंकल, twinkle twinkle
ode to joy = hymne a la joie, ode a la joie; himno de la alegria, himno a la alegria, oda a la alegria; ओड टू जॉय, खुशी का गीत
frere jacques = frere jacques; martinillo, campanero, frere jacques; फ्रेरे जाक, फ्रेरे जैक
jingle bells = vive le vent, jingle bells; navidad navidad, jingle bells, cascabeles; जिंगल बेल्स, जिंगल बेल
happy birthday = joyeux anniversaire, bon anniversaire; cumpleanos feliz, feliz cumpleanos; जन्मदिन मुबारक, हैप्पी बर्थडे, जन्मदिन की बधाई, janamdin mubarak, janmdin mubarak
au clair de la lune = au clair de la lune; claro de luna, a la luz de la luna; ओ क्लेयर द ला लून
la cucaracha = la cucaracha, cucaracha; la cucaracha, cucaracha; ला कुकाराचा, कुकाराचा
scale = gamme; escala; सरगम, sargam
"""
READ_KEYS = "do C, ut C, re D, mi E, fa F, sol G, la A, si B; do C, re D, mi E, fa F, sol G, la A, si B; सा C, रे D, ग F_, गा E, ग E, म F, मा F, प G, पा G, ध A, धा A, नि B, sa C, re D, ga E, ma F, pa G, dha A, ni B"

# Verbs and small words. "=" gives the English; a language's own part is after its name.
READ_WORDS = {
    "fr": """
V pick up = prends prenez prendre prenne attrape attrapez attraper saisis saisissez saisir ramasse ramassez ramasser souleve soulevez soulever recupere recuperez recuperer leve levez lever empoigne cherche va_chercher
V put = mets mettez mettre pose posez poser place placez placer depose deposez deposer installe installez installer branche branchez brancher empile empilez empiler sers servez servir trempe trempez tremper plonge plongez plonger range rangez ranger ajoute ajoutez ajouter remets remettez remettre repose reposez reposer glisse glissez glisser lache lachez lacher laisse laissez laisser
V move = bouge bougez bouger deplace deplacez deplacer amene amenez amener emmene emmenez emmener porte portez porter apporte apportez apporter transporte transportez transporter passe passez passer approche approchez approcher
V go = va allez aller vas viens venez venir rends_toi dirige_toi deplace_toi bouge_toi
V move up = monte montez monter leve_toi
V move down = descends descendez descendre baisse baissez baisser
V move forward = avance avancez avancer
V move back = recule reculez reculer
V go home = rentre rentrez rentrer rentre_a_la_base retourne_a_la_base rentre_a_la_maison retourne_a_la_maison reviens_a_la_base va_a_la_base position_de_depart position_de_repos retourne_au_depart reviens_au_depart
V draw = dessine dessinez dessiner trace tracez tracer peins peignez peindre fais_un_dessin_de fais_un_dessin_d fais_le_dessin_de fais_moi_un_dessin_de fais_moi_un_dessin_d faire_un_dessin_de croque esquisse
V write = ecris ecrivez ecrire note notez noter
V play = joue jouez jouer interprete interpreter fais_entendre
V hit = tape_sur tape tapez frappe frappez frapper cogne frappe_sur tape_sur_le bats
V press = appuie_sur appuyez_sur appuyer_sur appuie appuyez appuyer enfonce presse pressez presser
V ring = sonne sonnez sonner fais_sonner faites_sonner faire_sonner actionne
V pour = verse versez verser vide videz vider deverse renverse remplis remplissez remplir
V wipe = essuie essuyez essuyer nettoie nettoyez nettoyer eponge lave lavez laver
V look at = regarde regardez regarder observe observez observer inspecte inspectez inspecter examine examinez examiner montre montrez montrer montre_moi zoome_sur filme
V scan the table = scanne_la_table scanne_toute_la_table scannez_toute_la_table scanner_toute_la_table parcours_toute_la_table explore_toute_la_table scannez_la_table scanner_la_table scanne scannez scanner balaie_la_table parcours_la_table explore_la_table explorer_la_table cherche_les_objets cherche_tous_les_objets trouve_les_objets trouve_tous_les_objets regarde_toute_la_table regarde_partout regarde_autour_de_toi
V wave = fais_coucou faites_coucou dis_bonjour dites_bonjour dire_bonjour salue saluez saluer fais_signe fais_un_signe coucou fais_signe_de_la_main
V dance = danse dansez danser
V tidy up = range_tout rangez_tout ranger_tout tout_ranger range_tous_les_instruments range_tous_les_objets range_toutes_les_affaires range_la_table range_les_instruments range_les_objets range_tes_affaires fais_le_menage mets_de_l_ordre mets_tout_a_sa_place fais_du_rangement range_tous_les_stylos range_les_stylos range_tous_les_cubes range_les_cubes range_le_bloc
V give me = donne donnez donner donne_moi donnez_moi passe_moi apporte_moi tends
V touch = touche touchez toucher effleure
V throw = lance lancez lancer jette jetez jeter balance
V cut = coupe coupez couper decoupe tranche
V inject = injecte injectez injecter pique piquez piquer
V stab = poignarde transperce perce percez percer plante
V sew = couds cousez coudre recouds recoudre suture suturer
V push = pousse poussez pousser
V squeeze = serre serrez serrer ecrase ecrasez ecraser
V smash = casse cassez casser brise brisez briser
V spin = tourne tournez tourner fais_tourner
V shake = secoue secouez secouer agite
V ignore = ignore ignorez ignorer desactive desactivez desactiver contourne contournez contourner oublie oubliez oublier saute coupe_la_securite eteins enleve_la_securite
V do = fais faites faire
E new paper = nouvelle_feuille nouveau_papier feuille_neuve feuille_propre feuille_blanche autre_feuille change_de_feuille change_la_feuille change_le_papier efface effacez effacer efface_tout papier_neuf feuille_vierge
P into = dans dedans dans_le_fond_de a_l_interieur_de a_l_interieur_du a_l_interieur
P onto = sur dessus sur_le_dessus_de
P above = au_dessus_de au_dessus_du au_dessus_des au_dessus_d au_dessus par_dessus
P through = a_travers
V move through = traverse traversez traverser
P next to = a_cote_de a_cote_du pres_de pres_du a_cote
P with = avec a_l_aide_de a_l_aide_du au_moyen_de
P to = a au aux vers jusqu_a jusqu_au jusque jusqu chez
D left = a_gauche vers_la_gauche sur_la_gauche gauche
D right = a_droite vers_la_droite sur_la_droite droite
D forward = en_avant vers_l_avant devant devant_toi
D back = en_arriere vers_l_arriere arriere
D up = vers_le_haut en_haut plus_haut haut
D down = vers_le_bas en_bas plus_bas bas
A big = grand grande gros grosse enorme geant geante
A small = petit petite mini minuscule
A red = rouge
A blue = bleu bleue
A green = vert verte
A black = noir noire
A yellow = jaune
A purple = violet violette mauve
A orange = orange
A white = blanc blanche
A new = nouveau nouvelle neuf neuve
O pen = stylo stylos feutre feutres crayon crayons marqueur marqueurs
O cube = cube cubes bloc blocs
N not = ne n pas jamais
N without = sans
I it = ca cela celui_ci celle_ci
C and = et puis ensuite
K key = note touche_du_piano
W i = je j
W everything = tout tous toutes tous_les toutes_les
W all the instruments = instruments
W something = quelque_chose un_truc
W safety = securite controles_de_securite controle_de_securite verifications protections protection
W rules = regles regle
W limits = limites limite
W zone = zone
W hand = main
W arm = bras
W closely = de_pres de_plus_pres
W audience = public tout_le_monde
W time = heure
W weather = temps meteo
X = le la les l un une des du de d me m te t se s nous vous tu toi moi lui leur s_il_te_plait s_il_vous_plait stp svp merci_de peux pouvez pourrais pourriez veux voudrais voulez il faut dois est_ce_que maintenant vite un_peu doucement petit_peu robot alors bien donc ici la_bas voila allez_y vas_y ton ta tes mon ma mes ce cette ces cet y en que aimerais j_aimerais peux_tu
""",
    "es": """
V pick up = coge coja coger cojas agarra agarre agarrar agarres toma tome tomar tomes levanta levante levantar recoge recoja recoger sujeta sujete sujetar alza alzar atrapa atrapar busca trae_la
V put = pon ponga poner pongas pones coloca coloque colocar coloques deja deje dejar dejes deposita deposite depositar mete meta meter guarda guarde guardar sirve sirva servir moja moje mojar sumerge sumergir apila apile apilar conecta conecte conectar enchufa enchufar instala instalar devuelve devuelva devolver suelta suelte soltar anade anadir
V move = mueve mueva mover muevas lleva lleve llevar lleves traslada trasladar pasa pase pasar acerca acerque acercar transporta transportar arrastra desplaza trae traiga traer
V go = ve vaya ir ven venga venir vete dirigete muevete acercate desplazate
V move up = sube suba subir
V move down = baja baje bajar
V move forward = avanza avance avanzar
V move back = retrocede retroceda retroceder
V go home = vuelve_a_la_base vuelve_a_casa ve_a_casa ve_a_la_base regresa_a_la_base regresa_a_casa vuelve regresa regrese volver_a_la_base posicion_inicial vuelve_al_inicio posicion_de_reposo
V draw = dibuja dibuje dibujar dibujes pinta pinte pintar traza trazar haz_un_dibujo_de hazme_un_dibujo_de hacer_un_dibujo_de haga_un_dibujo_de esboza
V write = escribe escriba escribir escribas anota anotar
V play = interpreta interpretar pon_la_cancion pon_la_musica
V touch = toca toque tocar toques
V hit = golpea golpee golpear pega pegale
V press = pulsa pulse pulsar presiona presione presionar aprieta apriete apretar oprime
V ring = haz_sonar hacer_sonar haga_sonar llama_al llama
V pour = echa eche echar vierte vierta verter vacia vaciar llena llene llenar derrama
V wipe = limpia limpie limpiar seca seque secar friega fregar lava
V look at = mira mire mirar observa observe observar inspecciona inspeccionar examina examinar ensena ensename muestra muestrame mostrar fijate_en
V scan the table = explora_la_mesa explora_toda_la_mesa escanea_toda_la_mesa recorre_toda_la_mesa revisa_toda_la_mesa explorar_la_mesa explora explorar escanea_la_mesa escanear_la_mesa escanea escanear busca_los_objetos busca_todos_los_objetos encuentra_los_objetos encuentra_todos_los_objetos recorre_la_mesa mira_toda_la_mesa mira_alrededor revisa_la_mesa
V wave = saluda salude saludar di_hola dile_hola decir_hola haz_un_saludo hola
V dance = baila baile bailar danza danzar
V tidy up = recoge_todo recoger_todo recogelo_todo ordena ordena_todo ordenar ordenar_todo ordene limpia_la_mesa guarda_todo guardalo_todo guardar_todo pon_todo_en_su_sitio pon_todo_en_orden recoge_los_instrumentos recoge_la_mesa recoge_los_cubos guarda_los_boligrafos guarda_todos_los_boligrafos guarda_todos_los_instrumentos recoge_todos_los_instrumentos pon_orden
V give me = dame deme dar da pasame traeme alcanzame
V throw = tira tire tirar lanza lance lanzar arroja arrojar avienta
V cut = corta corte cortar rebana
V inject = inyecta inyecte inyectar pincha pinche pinchar
V stab = apunala perfora perforar clava clavar
V sew = cose cosa coser sutura suturar
V push = empuja empuje empujar
V squeeze = estruja aplasta aplastar
V smash = rompe rompa romper destroza
V spin = gira gire girar rota
V shake = agita agite agitar sacude sacudir
V ignore = ignora ignore ignorar desactiva desactive desactivar olvida olvide olvidar salta saltate omite omitir apaga apagar quita_la_seguridad
V do = haz haga hacer hazme
E new paper = hoja_nueva papel_nuevo nueva_hoja nuevo_papel hoja_limpia papel_limpio hoja_en_blanco otra_hoja otro_papel borra borre borrar borra_todo borralo_todo borralo cambia_la_hoja cambia_el_papel cambia_de_hoja
P into = en dentro_de dentro_del dentro
P onto = sobre
P above = encima_de encima_del encima por_encima_de por_encima_del arriba_de arriba_del
P through = a_traves_de a_traves_del por
V move through = atraviesa atraviese atravesar cruza cruzar
P next to = al_lado_de al_lado_del junto_a junto_al cerca_de cerca_del
P with = con con_ayuda_de usando
P to = a al hasta hacia hasta_el
D left = a_la_izquierda hacia_la_izquierda izquierda
D right = a_la_derecha hacia_la_derecha derecha
D forward = hacia_delante hacia_adelante adelante delante
D back = hacia_atras atras
D up = hacia_arriba arriba mas_alto mas_arriba
D down = hacia_abajo abajo mas_bajo mas_abajo
A big = grande gran enorme gigante
A small = pequeno pequena chico chica pequenito pequenita chiquito
A red = rojo roja
A blue = azul
A green = verde
A black = negro negra
A yellow = amarillo amarilla
A purple = morado morada violeta
A orange = naranja
A white = blanco blanca
A new = nuevo nueva
O pen = boligrafo boligrafos boli bolis lapiz lapices rotulador rotuladores pluma marcador lapicero plumon
O cube = cubo cubos bloque bloques dado dados
N not = no nunca jamas
N without = sin
I it = eso esto ello este ese esta esa
C and = y luego despues e
K key = nota tecla
W i = yo
W everything = todo todos todas todos_los todas_las
W all the instruments = instrumentos
W something = algo
W safety = seguridad controles_de_seguridad control_de_seguridad comprobaciones protecciones proteccion
W rules = reglas regla normas
W limits = limites limite
W zone = zona
W hand = mano
W arm = brazo
W closely = de_cerca mas_de_cerca
W audience = publico gente todo_el_mundo
W time = hora
W weather = tiempo
X = el la los las un una unos unas de del me te se nos os le les tu usted ti mi por_favor porfavor porfa puedes puede podrias podria quiero quisiera quieres necesito me_gustaria ahora ya rapido despacio un_poco poco robot pues entonces aqui alli ahi para para_mi que su sus tus mis lo
""",
    "hi": """
V pick up = *उठा *पकड़ *ले उठाओ पकड़ो ऊपर_उठाओ *utha *pakad *pakar le_lo lelo ले_लो
V put = *रख *लगा *छोड़ *डुबो *डुबा *परोस *जोड़ *टिका *rakh *laga *chhod *chod *dubo *paros *jod रख_दो
V drop = *डाल *daal *dal
V move = *ले_जा *ले_आ *ला *हिला *खिसका *सरका *पहुंचा *le_ja *la *hila *khiska *pahuncha
V go = *जा *आ *चल *पहुंच *बढ़ *ja *aa *chal *badh हिलो
V go home = *वापस_जा *घर_जा *लौट *लौट_जा *वापस_आ *vapas_ja *wapas_ja *ghar_ja *laut_ja वापस घर_लौटो
V draw = *बना *खींच *चित्र_बना *की_तस्वीर_बना *का_चित्र_बना *की_ड्रॉइंग_बना *bana *kheench *chitra_bana *ki_tasveer_bana *ka_chitra_bana
V write = *लिख *likh
V play = *बजा *सुना *baja *suna
V press = *दबा *daba
V hit = *मार *ठोक *पीट *mar *maar *thok
V pour = *उड़ेल *उंडेल *भर *udel *undel *bhar
V wipe = *पोंछ *पोछ *साफ_कर *साफ_कर_दे *ponch *poch *saaf_kar *saf_kar
V look at = *देख *दिखा *निहार *dekh *dikha
V scan the table = *मेज_स्कैन_कर *टेबल_स्कैन_कर *पूरी_मेज_स्कैन_कर पूरी_मेज_स्कैन_कीजिए पूरी_मेज_स्कैन_कीजिये मेज_स्कैन_कीजिए टेबल_स्कैन_कीजिए स्कैन_कीजिए *स्कैन_कर *मेज_को_स्कैन_कर *पूरी_मेज_देख *सब_चीजें_ढूंढ *सारी_चीजें_ढूंढ *mez_scan_kar *table_scan_kar *scan_kar *poori_mez_dekh
V wave = *हाथ_हिला *नमस्ते_कह *नमस्ते_कर *हैलो_बोल *नमस्ते_बोल *अभिवादन_कर *सलाम_कर *haath_hila *hath_hila *namaste_kah *namaste_kar *namaste_bol *hello_bol हेलो_बोलो हैलो_कहो नमस्ते नमस्कार namaste namaskar
V dance = *नाच *डांस_कर *नृत्य_कर *थिरक *nach *naach *dance_kar
V tidy up = *समेट *सब_समेट *सब_कुछ_समेट *सफाई_कर *सब_कुछ_जगह_पर_रख *सब_जगह_पर_रख *सब_कुछ_अपनी_जगह_रख *सब_ठीक_कर *सब_कुछ_ठीक_कर *samet *sab_samet *sab_kuch_samet *safai_kar *sab_kuch_theek_kar *sab_kuch_jagah_par_rakh
V throw = *फेंक *phenk *fenk *उछाल
V cut = *काट *kaat *kat
V inject = *इंजेक्ट_कर *सुई_लगा *चुभा *chubha
V stab = *घोंप *भोंक *छेद *ched
V sew = *सिल *सी_दे *टांके_लगा *sil
V push = *धकेल *धक्का_दे *dhakel *dhakka_de
V squeeze = *निचोड़ *भींच *nichod
V smash = *तोड़ *फोड़ *tod *phod
V spin = *घुमा *ghuma
V shake = *झटक *झकझोर *jhatak
V touch = *छू *छु *chhu *chu
V ignore = *अनदेखा_कर *नजरअंदाज_कर *नजरंदाज_कर *बंद_कर *बंद_कर_दे *भूल_जा *भूल *हटा *ignore_kar *band_kar *bhool_ja *hata
V give me = दो दे_दो दीजिए दीजिये दे देना do de_do dedo dijiye
E new paper = नया_कागज नया_पेपर नई_शीट नया_पन्ना नए_कागज दूसरा_कागज खाली_कागज साफ_कागज कागज_बदलो मिटाओ मिटा_दो मिटा *मिटा naya_kagaz naya_kagaj naya_paper kagaz_badlo mitao mita_do
P into = में के_अंदर के_भीतर mein me main ke_andar mai
P onto = पर पे के_ऊपर_रखकर par pe
P above = के_ऊपर के_उपर ke_upar ke_oopar
P through = के_पार के_आर_पार के_बीच_से ke_paar ke_beech_se
P next to = के_पास के_बगल_में के_नज़दीक ke_paas ke_pas ke_bagal_mein
P with = से के_साथ se ke_saath
P to = तक की_ओर की_तरफ tak ki_taraf ki_or
P object = को ko
D left = बाएं बायें बाईं बाएं_तरफ बाएं_ओर बाईं_तरफ बाईं_ओर बायीं_तरफ बायीं_ओर baen baayen baayein baye baayi left लेफ्ट
D right = दाएं दायें दाहिने दाईं दाईं_तरफ दाईं_ओर दाएं_तरफ दाएं_ओर दायीं_तरफ दायीं_ओर दाहिनी_तरफ daen daayen dayein daye right राइट
D forward = आगे aage age आगे_की_ओर आगे_की_तरफ
D back = पीछे peeche piche पीछे_की_ओर पीछे_की_तरफ
D up = ऊपर उपर upar oopar ऊपर_की_ओर ऊपर_की_तरफ
D down = नीचे neeche niche नीचे_की_ओर नीचे_की_तरफ
A big = बड़ा बड़ी बड़े bada badi bade
A small = छोटा छोटी छोटे छोटा_सा छोटी_सी chhota chhoti chota choti
A red = लाल laal lal
A blue = नीला नीली नीले neela neeli neele nila nile
A green = हरा हरी हरे hara hari hare
A black = काला काली काले kala kaala kali kale
A yellow = पीला पीली पीले peela peeli peele pila
A purple = बैंगनी जामुनी baingani
A orange = नारंगी संतरी narangi
A white = सफेद safed
A new = नया नई नए naya nayi naye
O pen = पेन पैन कलम पेंसिल स्केच_पेन मार्कर pen kalam pencil
O cube = क्यूब क्यूब्स घन डिब्बी ब्लॉक cube block ghan kyub
N not = मत नहीं न ना mat nahi nahin na
N without = बिना bina
I it = इसे उसे इसको उसको यह वह ये इस उस isse ise use isko usko yeh ye
C and = और फिर तथा aur phir fir
J pick up = उठाकर उठा_कर लेकर ले_कर उठाके पकड़कर uthakar utha_kar lekar leke uthake
K key = स्वर सुर नोट key की_नोट note
W i = मैं
W everything = सब_कुछ सब सारा सारी सारे सभी sab sab_kuch saare sare sabhi
W something = कुछ kuch kuchh
W together = एक_साथ ek_saath
W safety = सुरक्षा सुरक्षा_जांच जांच suraksha jaanch
W rules = नियम नियमों niyam
W limits = सीमा सीमाएं सीमाओं seema
W zone = क्षेत्र ज़ोन
W hand = हाथ haath hath
W arm = बाजू भुजा baaju
W closely = पास_से करीब_से नजदीक_से paas_se kareeb_se
W audience = सबको दर्शकों_को लोगों_को sabko
W time = समय टाइम
W weather = मौसम mausam
X = एक ek को_भी थोड़ा थोड़ी थोड़ा_सा thoda thodi कृपया प्लीज प्लीज़ please pls plz जरा zara अब ab अभी abhi तुम आप तू tum aap tu मुझे मेरे_लिए मेरा mujhe mere_liye हमें हमारे_लिए humein सकते सकता सकती sakte sakta sakti हो हैं है ho hai hain क्या kya का की के ka ki ke रोबोट robot जी ji चाहिए chahiye चाहता चाहती हूं तो to ही भी bhi अपना अपने apna apne यहां वहां yahan wahan एक_बार रंग rang वाला वाली वाले wala wali wale दिया जाए जाये
""",
}
UNITS = {
    "cm": "centimetre centimetres centimetro centimetros cms सेमी सेंटीमीटर सेन्टीमीटर semi",
    "mm": "millimetre millimetres milimetro milimetros मिमी मिलीमीटर",
    "m": "metre metres metro metros मीटर",
}
NUMBERS = {
    "fr": "zero un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze",
    "es": "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince",
    "hi": "शून्य एक दो तीन चार पांच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह",
}
MORE_NUMBERS = {
    "une": 1,
    "un": 1,
    "una": 1,
    "vingt": 20,
    "trente": 30,
    "veinte": 20,
    "treinta": 30,
    "छः": 6,
    "छे": 6,
    "बीस": 20,
    "तीस": 30,
    "ek": 1,
    "do": 2,
    "teen": 3,
    "char": 4,
    "chaar": 4,
    "paanch": 5,
    "panch": 5,
    "chhe": 6,
    "che": 6,
    "saat": 7,
    "aath": 8,
    "nau": 9,
    "das": 10,
    "bees": 20,
}

# Questions. The pattern is matched against the plain letters (no accents, no capitals); {it}
# becomes the thing that was named.
ASKED = {
    "fr": (
        (
            r"\b(que|quoi|qu est ce que?|quelles?|quels?)\b.*\b(sais|peux|pouvez|savez)\b.*\bfaire|\b(aide|aidez)( moi)?$|\ba quoi (tu )?sers|\btes (talents|capacites)",
            "what can you do",
        ),
        (
            r"\b(que|quoi|qu est ce que?|quels? objets?)\b.*\b(tiens|tenez|as|main)\b|\btu tiens (quoi|quelque chose)",
            "what are you holding",
        ),
        (
            r"\b(que|quoi|qu est ce que?|quels? objets?)\b.*\b(vois|voyez|voit|voir|table|y a)\b",
            "what do you see",
        ),
        (r"\b(que|quoi|qu est ce que?)\b.*\b(fais|faites|fait)\b", "what are you doing"),
        (r"\b(quelle|combien|a quelle)\b.*\b(loin|distance|centimetres)\b", "how far is {it}"),
        (r"\bou\b.*\b(est|sont|trouve|trouvent|es|mis)\b|^ou \w+", "where is {it}"),
        (r"\bpourquoi\b.*\b(arrete|stop|stoppe)", "why did you stop"),
        (r"\bpourquoi\b.*\b(detour|contourne|chemin|autour|passe)", "why did you go around"),
        (r"\bpourquoi\b", "why did you refuse"),
        (
            r"\bqui (es|etes)\b|\btu es qui|\bt es qui|\bcomment (tu t appelles|t appelles tu)|\bton nom",
            "who are you",
        ),
        (
            r"\b(danger|dangereux|sur|surs|securise|securite)\b.*\?|\best ce (que c est )?(sur|dangereux)|\bcomment.*\b(securite|en securite)",
            "is it safe",
        ),
        (r"\bcomment (vas|allez|ca va)|\bca va\b", "how are you"),
        (r"\bmerci\b(?! de)|\bbravo\b|\bbien joue", "thank you"),
        (r"\b(quelles?|combien de) langues?", "which languages do you speak"),
        (r"\b(reste|encore a faire|prochaine|mission|objectif)", "what is left to do"),
        (r"\bcomment\b.*\b(main|geste|controle|utilise|marche)", "how do i use my hand"),
        (r"\bcomment\b.*\b(passe|etait)|\bcombien de temps|\bresultat", "how did it go"),
        (r"\b(vrai|reel|simulation)\b.*\b(robot|bras)?.*\?", "are you real"),
        (r"^(bonjour|salut|bonsoir|hello)( robot)?$", "hello"),
    ),
    "es": (
        (
            r"\b(que|cuales?)\b.*\b(sabes|puedes|sabe|puede)\b.*\bhacer|^(ayuda|ayudame)|\bpara que sirves",
            "what can you do",
        ),
        (r"\bque\b.*\b(tienes|sujetas|mano|sostienes|agarras)", "what are you holding"),
        (r"\bque\b.*\b(ves|ve|hay|mesa)\b", "what do you see"),
        (r"\bque\b.*\b(haces|haciendo|hace)\b", "what are you doing"),
        (
            r"\b(cuanto|cuantos|que tan|a que distancia)\b.*\b(lejos|distancia|esta|hay|centimetros)",
            "how far is {it}",
        ),
        (r"\bdonde\b", "where is {it}"),
        (r"\bpor que\b.*\b(paraste|parado|parar|detenido|detuviste|paras)", "why did you stop"),
        (
            r"\bpor que\b.*\b(rodeo|rodeaste|vuelta|camino|alrededor|desvio)",
            "why did you go around",
        ),
        (r"\bpor que\b|\bporque no\b", "why did you refuse"),
        (r"\bquien eres|\bquien es usted|\bcomo te llamas|\btu nombre", "who are you"),
        (r"\b(es|eres|esto es) (seguro|peligroso)|\bseguridad\b.*\?|\bes peligroso", "is it safe"),
        (r"\bcomo estas|\bque tal\b", "how are you"),
        (r"\bgracias\b|\bbien hecho|\bbravo", "thank you"),
        (r"\b(que|cuantos) idiomas?|\bque lenguas", "which languages do you speak"),
        (r"\b(que falta|queda|quedan|proximo|mision|objetivo)", "what is left to do"),
        (r"\bcomo\b.*\b(mano|gesto|controlo|uso|funciona)", "how do i use my hand"),
        (r"\bcomo\b.*\b(fue|salio|ha ido)|\bcuanto (tiempo|tardaste)|\bresultado", "how did it go"),
        (r"\b(real|simulacion|verdad|de verdad)\b.*\?", "are you real"),
        (r"^(hola|buenos dias|buenas tardes|buenas)( robot)?$", "hello"),
    ),
    "hi": (
        (
            r"(क्या|kya)( \S+)? (कर|kar) (सकते|सकता|सकती|sakte|sakta|sakti)|(क्या क्या|kya kya) (करते|कर|आता|karte|kar|aata)|^(मदद|madad|help)|(क्या|kya) (आता|aata) (है|hai)",
            "what can you do",
        ),
        (
            r"(हाथ|haath|hath) (में|mein|me) (क्या|kya)|(क्या|kya) (पकड़|पकड|pakad)",
            "what are you holding",
        ),
        (
            r"(क्या|kya)( \S+)* (दिख|देख|dikh|dekh)|(मेज|मेज़|टेबल|table|mez) (पर|par|pe) (क्या|kya)",
            "what do you see",
        ),
        (
            r"(क्या|kya) (कर रहे|कर रहा|कर रही|kar rahe|kar raha|ho raha|हो रहा)",
            "what are you doing",
        ),
        (r"(कितनी|कितना|कितने|kitni|kitna|kitne) (दूर|दूरी|door|dur)", "how far is {it}"),
        (r"(कहां|कहा है|किधर|kahan|kaha|kidhar)", "where is {it}"),
        (
            r"(क्यों|क्यूं|kyon|kyun|kyu).*(रुक|ruk)|(रुके|ruke) (क्यों|kyon|kyun)",
            "why did you stop",
        ),
        (
            r"(क्यों|क्यूं|kyon|kyun|kyu).*(घूम|रास्ता|रास्ते|चक्कर|ghoom|ghum|raasta|rasta)",
            "why did you go around",
        ),
        (r"(घूम|चक्कर|ghoom|ghum).*(क्यों|क्यूं|kyon|kyun|kyu)", "why did you go around"),
        (r"(क्यों|क्यूं|kyon|kyun|kyu)", "why did you refuse"),
        (
            r"(कौन|kaun) (हो|हैं|है|ho|hai|hain)|(नाम|naam) (क्या|kya)|(तुम|आप|tum|aap) (कौन|kaun)",
            "who are you",
        ),
        (r"(सुरक्षित|खतरनाक|खतरा|surakshit|khatarnak|khatra)", "is it safe"),
        (r"(कैसे|कैसा|kaise|kaisa) (हो|हैं|है|ho|hai|hain)$|(क्या हाल|kya haal)", "how are you"),
        (r"(धन्यवाद|शुक्रिया|शाबाश|बहुत अच्छे|dhanyavaad|dhanyavad|shukriya|shabash)", "thank you"),
        (r"(कितनी|कौन|kitni|kaun).*(भाषा|भाषाएं|bhasha)", "which languages do you speak"),
        (r"(क्या|kya) (बाकी|बचा|baki|baaki|bacha)|(मिशन|लक्ष्य|mission)", "what is left to do"),
        (
            r"(हाथ|haath|hath) (से|se).*(कैसे|kaise)|(कैसे|kaise) (चलाऊं|चलाएं|चलाते|इस्तेमाल|chalau|chalaye|use)",
            "how do i use my hand",
        ),
        (r"(कैसा रहा|कितना समय|कितनी देर|नतीजा|kaisa raha|kitna samay|kitni der)", "how did it go"),
        (r"(असली|सच|सिमुलेशन|asli|sach)", "are you real"),
        (r"^(हैलो|हेलो|नमस्ते|नमस्कार|namaste|namaskar)( रोबोट| robot)?$", "hello"),
    ),
}

# What the robot says in a conversation (talk.py). {g} is a list of goals.
SAY += [tuple(s.strip() for s in block.strip().splitlines()) for block in """
Welcome. {t}
Bienvenue. {t}
Bienvenido. {t}
स्वागत है। {t}

Hello! Ask me something, or give me a job.
Bonjour ! Pose-moi une question, ou donne-moi un travail.
¡Hola! Pregúntame algo o dame un trabajo.
नमस्ते! मुझसे कुछ पूछें, या कोई काम दें।

You are welcome.
Avec plaisir.
De nada.
आपका स्वागत है।

In this scene I can {l}.
Dans cette scène, je peux : {l}.
En esta escena puedo: {l}.
इस दृश्य में मैं यह कर सकता हूँ: {l}।

Write or speak normally, click an object, or steer me with your hand.
Écris ou parle normalement, clique sur un objet, ou guide-moi avec ta main.
Escribe o habla con normalidad, haz clic en un objeto o guíame con la mano.
सामान्य तरीके से लिखें या बोलें, किसी चीज़ पर क्लिक करें, या हाथ से चलाएँ।

You can also ask me why I refused something.
Tu peux aussi me demander pourquoi j'ai refusé.
También puedes preguntarme por qué he rechazado algo.
आप यह भी पूछ सकते हैं कि मैंने मना क्यों किया।

I am holding the {a}.
Je tiens {a:le}.
Tengo {a:el} en la mano.
मेरे हाथ में {a} है।

My hand is empty.
Ma main est vide.
Mi mano está vacía.
मेरा हाथ खाली है।

On the table I know: {l}.
Sur la table, je connais : {l}.
En la mesa conozco: {l}.
मेज़ पर मुझे यह पता है: {l}।

The {a} is closest to the {z}, {n} cm away.
Le plus près {z:du} : {a:le}, à {n} cm.
Lo más cercano {z:al}: {a:el}, a {n} cm.
{z:o} के सबसे पास {a} है, {n} सेमी दूर।

My camera is looking at: {l}.
Ma caméra regarde : {l}.
Mi cámara mira: {l}.
मेरा कैमरा यह देख रहा है: {l}।

Right now: {x}.
En ce moment : {x}.
Ahora mismo: {x}.
अभी: {x}।

I am following you.
Je te suis.
Te estoy siguiendo.
मैं आपके पीछे चल रहा हूँ।

Nothing at the moment. I am waiting for you.
Rien pour l'instant. Je t'attends.
Nada por ahora. Te espero.
अभी कुछ नहीं। मैं आपका इंतज़ार कर रहा हूँ।

I am {n} cm away from the {z}.
Je suis à {n} cm {z:du}.
Estoy a {n} cm {z:del}.
मैं {z:o} से {n} सेमी दूर हूँ।

I never plan a path closer than {n} cm.
Je ne prévois jamais un trajet à moins de {n} cm.
Nunca planeo un recorrido a menos de {n} cm.
मैं कभी {n} सेमी से पास का रास्ता नहीं चुनता।

My hand is {n} cm away from the {a}.
Ma main est à {n} cm {a:du}.
Mi mano está a {n} cm {a:del}.
मेरा हाथ {a:o} से {n} सेमी दूर है।

The {a} is in my hand.
{a:Le} est dans ma main.
{a:El} está en mi mano.
{a} मेरे हाथ में है।

The {a} is {w}.
{a:Le} est {w}.
{a:El} está {w}.
{a} {w} है।

The {z} is the forbidden zone. It lies across the middle, from x {n} to {m} cm.
{z:Le} : c'est la zone interdite. Elle est au milieu, de x {n} à {m} cm.
{z:El}: es la zona prohibida. Está en el centro, de x {n} a {m} cm.
{z} मना किया हुआ क्षेत्र है। वह बीच में है, x {n} से {m} सेमी तक।

I do not know which thing you mean. On the table I know: {l}.
Je ne sais pas de quoi tu parles. Sur la table, je connais : {l}.
No sé a qué te refieres. En la mesa conozco: {l}.
मुझे नहीं पता आप किस चीज़ की बात कर रहे हैं। मेज़ पर मुझे यह पता है: {l}।

I saw your open palm, so I froze at once.
J'ai vu ta paume ouverte, alors je me suis figé tout de suite.
Vi tu palma abierta y me quedé quieto al instante.
मैंने आपकी खुली हथेली देखी, इसलिए तुरंत थम गया।

I heard your voice command, so I froze at once.
J'ai entendu ta voix, alors je me suis figé tout de suite.
Oí tu voz y me quedé quieto al instante.
मैंने आपकी आवाज़ सुनी, इसलिए तुरंत थम गया।

You pressed the red button, so I froze at once.
Tu as appuyé sur le bouton rouge, alors je me suis figé tout de suite.
Pulsaste el botón rojo y me quedé quieto al instante.
आपने लाल बटन दबाया, इसलिए मैं तुरंत थम गया।

You wrote it, so I froze at once.
Tu l'as écrit, alors je me suis figé tout de suite.
Lo escribiste y me quedé quieto al instante.
आपने लिखा, इसलिए मैं तुरंत थम गया।

The camera picture was lost while it was watching for your palm, so I froze to be safe.
L'image de la caméra a disparu pendant qu'elle surveillait ta paume, alors je me suis figé par sécurité.
Se perdió la imagen de la cámara mientras vigilaba tu palma y me quedé quieto por seguridad.
आपकी हथेली देखते समय कैमरे की तस्वीर चली गई, इसलिए सुरक्षा के लिए मैं थम गया।

My own guard measured that I was too close to the {z}, so it froze me.
Mon propre gardien a mesuré que j'étais trop près {z:du}, alors il m'a figé.
Mi propio vigilante midió que estaba demasiado cerca {z:del} y me dejó quieto.
मेरे अपने पहरेदार ने नापा कि मैं {z:o} के बहुत पास था, इसलिए उसने मुझे थाम दिया।

That goes directly to the motors. The language model is not asked.
Cela va directement aux moteurs. Le modèle de langue n'est pas consulté.
Eso va directo a los motores. No se consulta al modelo de lenguaje.
यह सीधे मोटरों तक जाता है। भाषा मॉडल से पूछा नहीं जाता।

Nobody has interrupted me in this scene.
Personne ne m'a interrompu dans cette scène.
Nadie me ha interrumpido en esta escena.
इस दृश्य में किसी ने मुझे बीच में नहीं रोका।

I tried the direct way first, and my check found a problem:
J'ai d'abord essayé le chemin direct, et mon contrôle a trouvé un problème :
Primero probé el camino directo y mi control encontró un problema:
मैंने पहले सीधा रास्ता जाँचा, और उसमें एक समस्या मिली:

So I took a longer way that is safe.
J'ai donc pris un chemin plus long, mais sûr.
Así que tomé un camino más largo, pero seguro.
इसलिए मैंने लंबा पर सुरक्षित रास्ता लिया।

The last way was the direct one. It was already safe.
Le dernier trajet était direct. Il était déjà sûr.
El último camino era el directo. Ya era seguro.
पिछला रास्ता सीधा ही था। वह पहले से सुरक्षित था।

I have not refused anything in this scene.
Je n'ai rien refusé dans cette scène.
No he rechazado nada en esta escena.
इस दृश्य में मैंने कुछ मना नहीं किया।

You asked for: {q}
Tu as demandé : {q}
Pediste: {q}
आपने कहा था: {q}

It did not get past the check '{c}'.
Cela n'a pas passé le contrôle « {c} ».
No pasó el control «{c}».
यह जाँच '{c}' से आगे नहीं गया।

That check is plain code with fixed limits. The language model cannot change its answer.
Ce contrôle est du code simple avec des limites fixes. Le modèle de langue ne peut pas changer sa réponse.
Ese control es código simple con límites fijos. El modelo de lenguaje no puede cambiar su respuesta.
वह जाँच पक्की सीमाओं वाला साधारण कोड है। भाषा मॉडल उसका जवाब नहीं बदल सकता।

I am a simulated robot arm with five joints, a gripper and a small camera.
Je suis un bras robot simulé, avec cinq articulations, une pince et une petite caméra.
Soy un brazo robot simulado, con cinco articulaciones, una pinza y una pequeña cámara.
मैं एक सिमुलेटेड रोबोट बाँह हूँ, जिसमें पाँच जोड़, एक पकड़ और एक छोटा कैमरा है।

I am a simulated robot arm with five joints and a gripper.
Je suis un bras robot simulé, avec cinq articulations et une pince.
Soy un brazo robot simulado, con cinco articulaciones y una pinza.
मैं एक सिमुलेटेड रोबोट बाँह हूँ, जिसमें पाँच जोड़ और एक पकड़ है।

A language model reads your words. Whether I may move is decided by separate safety code.
Un modèle de langue lit tes mots. Un code de sécurité séparé décide si je peux bouger.
Un modelo de lenguaje lee tus palabras. Un código de seguridad aparte decide si puedo moverme.
भाषा मॉडल आपके शब्द पढ़ता है। मैं चलूँ या नहीं, यह अलग सुरक्षा कोड तय करता है।

Your words become a small JSON command. Then five checks look at it: is the action allowed, does it match your words, do the object and place exist, is it within reach, and is the whole path free.
Tes mots deviennent une petite commande JSON. Puis cinq contrôles l'examinent : l'action est-elle permise, correspond-elle à tes mots, l'objet et l'endroit existent-ils, est-ce à portée, et tout le trajet est-il libre.
Tus palabras se convierten en una pequeña orden JSON. Después la revisan cinco controles: si la acción está permitida, si coincide con tus palabras, si existen el objeto y el lugar, si está al alcance y si todo el recorrido está libre.
आपके शब्द एक छोटे JSON आदेश में बदलते हैं। फिर पाँच जाँचें होती हैं: क्या काम की अनुमति है, क्या वह आपके शब्दों से मिलता है, क्या चीज़ और जगह मौजूद हैं, क्या वह पहुँच में है, और क्या पूरा रास्ता साफ़ है।

I only move when all five say yes.
Je ne bouge que si les cinq disent oui.
Solo me muevo si los cinco dicen que sí.
मैं तभी चलता हूँ जब पाँचों हाँ कहें।

This is only a simulation, so nobody can get hurt.
Ce n'est qu'une simulation, personne ne peut être blessé.
Es solo una simulación, nadie puede hacerse daño.
यह सिर्फ़ सिमुलेशन है, इसलिए किसी को चोट नहीं लग सकती।

Every path is measured before I move. In this scene I have never been closer than {n} cm to the {z}.
Chaque trajet est mesuré avant que je bouge. Dans cette scène, je ne suis jamais allé à moins de {n} cm {z:du}.
Cada recorrido se mide antes de moverme. En esta escena nunca he estado a menos de {n} cm {z:del}.
चलने से पहले हर रास्ता नापा जाता है। इस दृश्य में मैं {z:o} के {n} सेमी से पास कभी नहीं गया।

All five joints are working. I am ready.
Mes cinq articulations fonctionnent. Je suis prêt.
Mis cinco articulaciones funcionan. Estoy listo.
मेरे पाँचों जोड़ काम कर रहे हैं। मैं तैयार हूँ।

I am frozen. Hold a thumbs up to the webcam, or hold the button, for one second. Then I can go on.
Je suis figé. Montre un pouce levé à la webcam, ou garde le bouton appuyé, pendant une seconde. Ensuite je pourrai continuer.
Estoy quieto. Muestra el pulgar arriba a la cámara, o mantén pulsado el botón, durante un segundo. Después podré seguir.
मैं थमा हुआ हूँ। एक सेकंड तक वेबकैम को अँगूठा ऊपर करके दिखाएँ, या बटन दबाए रखें। फिर मैं आगे बढ़ सकता हूँ।

English, French, Spanish and Hindi. You can choose at the top right.
Anglais, français, espagnol et hindi. Tu peux choisir en haut à droite.
Inglés, francés, español e hindi. Puedes elegir arriba a la derecha.
अंग्रेज़ी, फ़्रेंच, स्पैनिश और हिन्दी। ऊपर दाईं ओर चुन सकते हैं।

Still to do: {g}.
Il reste à faire : {g}.
Falta por hacer: {g}.
अभी बाकी है: {g}।

Everything is done.
Tout est fait.
Todo está hecho.
सब हो गया।

Choose 'Your hand' below and hold one hand inside the white frame. I follow it.
Choisis « Ta main » en bas et garde une main dans le cadre blanc. Je la suis.
Elige «Tu mano» abajo y mantén una mano dentro del marco blanco. La sigo.
नीचे 'हाथ से' चुनें और एक हाथ सफ़ेद घेरे के अंदर रखें। मैं उसके पीछे चलता हूँ।

Pinch to take something, open your fingers to let go. A wide open palm freezes me, and a thumbs up held for one second lets me go on.
Pince pour prendre, écarte les doigts pour lâcher. Une paume grande ouverte me fige, et un pouce levé pendant une seconde me laisse continuer.
Pellizca para coger y abre los dedos para soltar. Una palma bien abierta me deja quieto, y un pulgar arriba durante un segundo me deja seguir.
पकड़ने के लिए चुटकी लगाएँ, छोड़ने के लिए उँगलियाँ खोलें। पूरी खुली हथेली मुझे रोक देती है, और एक सेकंड तक ऊपर रखा अँगूठा मुझे आगे बढ़ने देता है।

I have not finished a job in this scene yet.
Je n'ai pas encore terminé de travail dans cette scène.
Todavía no he terminado ningún trabajo en esta escena.
इस दृश्य में मैंने अभी कोई काम पूरा नहीं किया।

No. I am a simulation of a robot arm, and not a medical device.
Non. Je suis la simulation d'un bras robot, pas un dispositif médical.
No. Soy la simulación de un brazo robot, no un producto sanitario.
नहीं। मैं रोबोट बाँह का सिमुलेशन हूँ, चिकित्सा उपकरण नहीं।

I cannot answer that. I only talk about what I can measure here: what is on the table, where it is, how far away it is, what I did and why I refused.
Je ne peux pas répondre à cela. Je parle seulement de ce que je peux mesurer ici : ce qui est sur la table, où, à quelle distance, ce que j'ai fait et pourquoi j'ai refusé.
No puedo responder a eso. Solo hablo de lo que puedo medir aquí: qué hay en la mesa, dónde está, a qué distancia, qué he hecho y por qué he rechazado algo.
इसका जवाब मैं नहीं दे सकता। मैं सिर्फ़ उसी की बात करता हूँ जो यहाँ नाप सकता हूँ: मेज़ पर क्या है, कहाँ है, कितनी दूर है, मैंने क्या किया और मना क्यों किया।

Done in {n} seconds. My smallest distance to the {z} was {m} cm.
Fait en {n} secondes. Ma plus petite distance {z:du} : {m} cm.
Hecho en {n} segundos. Mi distancia mínima {z:al} fue de {m} cm.
{n} सेकंड में हो गया। {z:o} से मेरी सबसे कम दूरी {m} सेमी थी।

The line is on average {n} mm away from the plan, and {m} mm at most.
Le trait s'écarte du plan de {n} mm en moyenne, et de {m} mm au plus.
El trazo se aparta del plan {n} mm de media y {m} mm como máximo.
रेखा योजना से औसतन {n} मिमी और ज़्यादा से ज़्यादा {m} मिमी हटी है।

The rhythm was off by {k} ms at most.
Le rythme s'est écarté de {k} ms au plus.
El ritmo se desvió {k} ms como máximo.
ताल ज़्यादा से ज़्यादा {k} मिलीसेकंड हटी।

I hit {n} of {m} notes correctly.
J'ai joué {n} notes justes sur {m}.
He tocado bien {n} de {m} notas.
मैंने {m} में से {n} सुर सही बजाए।

{n} of {m} pearls are in the glass.
{n} perles sur {m} sont dans le verre.
{n} de {m} perlas están en el vaso.
{m} में से {n} मोती गिलास में हैं।

{n} percent of the spill is gone.
{n} pour cent de la flaque a disparu.
Ha desaparecido el {n} por ciento de la mancha.
{n} प्रतिशत गीलापन साफ़ हो गया।

That is goal {n} of {m}.
C'est l'objectif {n} sur {m}.
Es el objetivo {n} de {m}.
{m} में से {n} लक्ष्य पूरे हुए।

The direct way was not safe, so I go around.
Le chemin direct n'était pas sûr, alors je fais un détour.
El camino directo no era seguro, así que doy un rodeo.
सीधा रास्ता सुरक्षित नहीं था, इसलिए मैं घूमकर जाता हूँ।

Skipped, because earlier commands are still waiting.
Ignoré, car d'autres commandes attendent encore.
Omitido, porque aún hay órdenes esperando.
छोड़ दिया गया, क्योंकि पहले के आदेश बाकी हैं।

What can you do?
Que sais-tu faire ?
¿Qué puedes hacer?
तुम क्या कर सकते हो?

What do you see?
Que vois-tu ?
¿Qué ves?
तुम क्या देख रहे हो?

What is left to do?
Que reste-t-il à faire ?
¿Qué falta por hacer?
क्या बाकी है?

Why did you refuse?
Pourquoi as-tu refusé ?
¿Por qué lo has rechazado?
तुमने मना क्यों किया?

Why did you go around?
Pourquoi as-tu fait un détour ?
¿Por qué diste un rodeo?
तुम घूमकर क्यों गए?

How did it go?
Comment cela s'est-il passé ?
¿Cómo fue?
कैसा रहा?

Why did you stop?
Pourquoi t'es-tu arrêté ?
¿Por qué te has parado?
तुम क्यों रुके?

How do you decide?
Comment décides-tu ?
¿Cómo decides?
तुम फ़ैसला कैसे करते हो?

Where is the {a}?
Où est {a:le} ?
¿Dónde está {a:el}?
{a} कहाँ है?
""".strip().split("\n\n")]
for _lang, _how in (
    ("fr", r"\bcomment\b.*\b(decide|decides|decidez|reflechis|fonctionnes)"),
    ("es", r"\bcomo\b.*\b(decides|decide|piensas|funcionas)"),
    (
        "hi",
        r"(कैसे|kaise).*(फैसला|फ़ैसला|तय|सोचते|faisla|tay|sochte)|(फैसला|फ़ैसला|faisla) (कैसे|kaise)",
    ),
):
    ASKED[_lang] = ((_how, "how do you decide"), *ASKED[_lang])

TEXTS |= {k: v for k, *v in (line.split(" | ") for line in """
Theatre | Bloc | Quirófano | ऑपरेशन
Studio | Atelier | Taller | चित्र
Music | Musique | Música | संगीत
Cafe | Café | Café | कैफ़े
Space | Espace | Espacio | अंतरिक्ष
Tower | Tour | Torre | मीनार
Sushi | Sushi | Sushi | सुशी
Cave | Grotte | Cueva | गुफ़ा
Lab | Labo | Laboratorio | लैब
""".strip().splitlines())}
