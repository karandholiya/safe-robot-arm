// The page's own words in four languages. English is the key, so a missing line simply stays English.
// {a:le} is a name with its article; the names and their forms come from the server.
const WORDS = `
Safe robot arm|Bras robot sûr|Brazo robot seguro|सुरक्षित रोबोट बाँह
Simulation only. Not a medical device.|Simulation uniquement. Pas un dispositif médical.|Solo simulación. No es un producto sanitario.|सिर्फ़ सिमुलेशन। यह चिकित्सा उपकरण नहीं है।
This browser cannot show the 3D picture at the moment. Close heavy programs, or turn on graphics acceleration in the browser settings.|Ce navigateur ne peut pas afficher l'image 3D pour le moment. Ferme les programmes lourds ou active l'accélération graphique dans les réglages du navigateur.|Este navegador no puede mostrar la imagen 3D en este momento. Cierra los programas pesados o activa la aceleración gráfica en los ajustes del navegador.|यह ब्राउज़र अभी 3D तस्वीर नहीं दिखा सकता। भारी प्रोग्राम बंद करें या ब्राउज़र की सेटिंग में ग्राफ़िक्स एक्सेलरेशन चालू करें।
Try again|Réessayer|Intentar de nuevo|फिर कोशिश करें
Opening the scene|Ouverture de la scène|Abriendo la escena|दृश्य खुल रहा है
Reset|Recommencer|Reiniciar|फिर से शुरू
Mission complete|Mission accomplie|Misión cumplida|मिशन पूरा
Play again|Rejouer|Otra vez|फिर खेलें
Next scene|Scène suivante|Siguiente escena|अगला दृश्य
Details|Détails|Detalles|विवरण
Tell it|Parler|Hablar|बोलकर
Your hand|Ta main|Tu mano|हाथ से
Mouse|Souris|Ratón|माउस
Stop|Stop|Parar|रुको
Send|Envoyer|Enviar|भेजें
Move|Bouge|Mueve|चलाएँ
The gripper follows your pointer|La main du robot suit ton curseur|La mano del robot sigue tu puntero|रोबोट का हाथ आपके पॉइंटर के पीछे चलता है
Click|Clique|Haz clic|क्लिक करें
Grab what is below it, or press a key|Prend l'objet dessous ou appuie sur une touche|Coge lo que hay debajo o pulsa una tecla|नीचे की चीज़ उठाता है या बटन दबाता है
Hold the button|Garde le bouton appuyé|Mantén el botón pulsado|बटन दबाए रखें
With a pen in the hand you draw|Avec un stylo en main, tu dessines|Con un bolígrafo en la mano, dibujas|हाथ में पेन हो तो आप चित्र बनाते हैं
Esc|Échap|Esc|Esc
Stops the robot|Arrête le robot|Para el robot|रोबोट को रोकता है
Safety checks|Contrôles de sécurité|Controles de seguridad|सुरक्षा जाँच
What the parser returned|Ce que l'analyseur a renvoyé|Lo que devolvió el analizador|पार्सर ने क्या लौटाया
Activity|Activité|Actividad|गतिविधि
Stop with an open palm (uses the webcam)|Arrêt avec la paume ouverte (utilise la webcam)|Parar con la palma abierta (usa la cámara web)|खुली हथेली से रोकें (वेबकैम चलेगा)
Show the shapes the checker measures|Montrer les formes que le contrôle mesure|Mostrar las formas que mide el control|वे आकार दिखाएँ जिन्हें जाँच नापती है
Conversation|Conversation|Conversación|बातचीत
Read the answers aloud|Lire les réponses à voix haute|Leer las respuestas en voz alta|जवाब बोलकर सुनाएँ
Language|Langue|Idioma|भाषा
Sound|Son|Sonido|आवाज़
Reset the camera view|Recentrer la vue|Centrar la vista|कैमरा सीधा करें
Voice commands|Commandes vocales|Órdenes por voz|बोलकर आदेश
Approved.|Accepté.|Aprobado.|मंज़ूर।
I need more detail.|Il me faut plus de détails.|Necesito más detalles.|मुझे और जानकारी चाहिए।
Refused.|Refusé.|Rechazado.|मना किया।
Action allowed|Action permise|Acción permitida|काम की अनुमति
Matches your words|Correspond à tes mots|Coincide con tus palabras|आपके शब्दों से मेल
Object and place|Objet et endroit|Objeto y lugar|चीज़ और जगह
Workspace|Espace de travail|Espacio de trabajo|काम की जगह
Whole path|Trajet entier|Todo el recorrido|पूरा रास्ता
an earlier step|une étape prévue plus tôt|un paso previsto antes|पहले से तय चरण
All steps|Toutes les étapes|Todos los pasos|सभी चरण
now|maintenant|ahora|अभी
Distance to the {z}, in centimetres|Distance de sécurité ({z}), en centimètres|Distancia de seguridad ({z}), en centímetros|सुरक्षित दूरी ({z}), सेंटीमीटर में
Plans stay above {n} cm|Les trajets restent au-dessus de {n} cm|Los planes quedan por encima de {n} cm|योजना {n} सेमी से ऊपर रहती है
The curve moves as soon as the robot does.|La courbe bouge dès que le robot bouge.|La curva se mueve en cuanto se mueve el robot.|रोबोट के चलते ही रेखा चलती है।
Planned: at least {a} cm. Closest so far: {b} cm.|Prévu : au moins {a} cm. Le plus près jusqu'ici : {b} cm.|Previsto: al menos {a} cm. Lo más cerca hasta ahora: {b} cm.|योजना: कम से कम {a} सेमी। अब तक सबसे पास: {b} सेमी।
Last job: planned at least {a} cm, measured {b} cm.|Dernière tâche : au moins {a} cm prévus, {b} cm mesurés.|Última tarea: previsto al menos {a} cm, medido {b} cm.|पिछला काम: योजना कम से कम {a} सेमी, नापा गया {b} सेमी।
Save the record of this scene|Enregistrer le journal de cette scène|Guardar el registro de esta escena|इस दृश्य का रिकॉर्ड सहेजें
Stop word|Mot d'arrêt|Palabra de parada|रोकने का शब्द
No 3D graphics.|Pas de 3D.|Sin gráficos 3D.|3D नहीं चल रहा।
This browser cannot show the robot.|Ce navigateur ne peut pas afficher le robot.|Este navegador no puede mostrar el robot.|यह ब्राउज़र रोबोट नहीं दिखा सकता।
{z:Le}. The robot keeps 1.5 cm away.|{z:Le}. Le robot reste à 1,5 cm.|{z:El}. El robot se queda a 1,5 cm.|{z}। रोबोट 1.5 सेमी दूर रहता है।
Put {a:le} here|Poser {a:le} ici|Poner {a:el} aquí|{a:o} को यहाँ रखें
Put {a:le} here: {b}|Poser {a:le} ici : {b}|Poner {a:el} aquí: {b}|{a:o} को यहाँ रखें: {b}
Put {a:le} on {b:le}|Poser {a:le} sur {b:le}|Poner {a:el} sobre {b:el}|{a:o} को {b:o} पर रखें
Out of reach|Hors de portée|Fuera de alcance|पहुँच से बाहर
{b}. Click to choose it.|{b}. Clique pour choisir.|{b}. Haz clic para elegir.|{b}। चुनने के लिए क्लिक करें।
Now click where it should go.|Clique maintenant à l'endroit voulu.|Ahora haz clic donde debe ir.|अब वहाँ क्लिक करें जहाँ रखना है।
Nothing chosen.|Rien de choisi.|Nada elegido.|कुछ नहीं चुना।
Click an object first.|Clique d'abord sur un objet.|Haz clic primero en un objeto.|पहले किसी चीज़ पर क्लिक करें।
Room view|Vue de la salle|Vista de la sala|कमरे का दृश्य
Arm camera|Caméra du bras|Cámara del brazo|बाँह का कैमरा
Click to swap back|Clique pour revenir|Haz clic para volver|वापस बदलने के लिए क्लिक करें
Click to enlarge|Clique pour agrandir|Haz clic para ampliar|बड़ा करने के लिए क्लिक करें
In the picture: {l}|Dans l'image : {l}|En la imagen: {l}|तस्वीर में: {l}
Nothing to pick up in the picture|Rien à prendre dans l'image|Nada que coger en la imagen|तस्वीर में उठाने लायक कुछ नहीं
Understanding…|Je réfléchis…|Pensando…|समझ रहा हूँ…
Not sent.|Pas envoyé.|No enviado.|नहीं भेजा गया।
Check that the robot program is running, then try again.|Vérifie que le programme du robot tourne, puis réessaie.|Comprueba que el programa del robot está en marcha y prueba otra vez.|देखें कि रोबोट का प्रोग्राम चल रहा है, फिर कोशिश करें।
Stopped.|Arrêté.|Parado.|रुक गया।
heard|entendu|oído|सुना
demo|démo|demo|डेमो
Not reached|Pas atteint|No llegó aquí|यहाँ तक नहीं पहुँचा
This is where it was stopped|C'est ici que cela s'est arrêté|Aquí se detuvo|यहीं रोका गया
Read as|Lu comme|Leído como|ऐसे पढ़ा
From|Source|Origen|स्रोत
Safety check|Contrôle de sécurité|Control de seguridad|सुरक्षा जाँच
language model|modèle de langage|modelo de lenguaje|भाषा मॉडल
rules|règles|reglas|नियम
known sentence|phrase connue|frase conocida|जाना हुआ वाक्य
stop words|mots d'arrêt|palabras de parada|रोकने के शब्द
click|clic|clic|क्लिक
answer|réponse|respuesta|जवाब
No command yet.|Pas encore de commande.|Todavía no hay órdenes.|अभी कोई आदेश नहीं।
Ready.|Prêt.|Listo.|तैयार।
Click an object, type, or use your hand.|Clique sur un objet, écris, ou utilise ta main.|Haz clic en un objeto, escribe o usa la mano.|किसी चीज़ पर क्लिक करें, लिखें, या हाथ से चलाएँ।
Keep holding until the button is full.|Garde appuyé jusqu'à ce que le bouton soit plein.|Mantén pulsado hasta que se llene el botón.|बटन भरने तक दबाए रखें।
Not now.|Pas maintenant.|Ahora no.|अभी नहीं।
Your hand is in control.|Ta main commande.|Tu mano tiene el control.|आपका हाथ चला रहा है।
You have control.|Tu commandes.|Tienes el control.|नियंत्रण आपके पास है।
Type, speak, or click an object.|Écris, parle, ou clique sur un objet.|Escribe, habla o haz clic en un objeto.|लिखें, बोलें, या किसी चीज़ पर क्लिक करें।
Follow the instructions below.|Suis les instructions ci-dessous.|Sigue las instrucciones de abajo.|नीचे दिए निर्देश देखें।
Move over the table. The robot follows and keeps out of the red zone.|Déplace-toi sur la table. Le robot suit et évite la zone rouge.|Muévete sobre la mesa. El robot te sigue y evita la zona roja.|मेज़ पर चलाएँ। रोबोट पीछे चलता है और लाल क्षेत्र से दूर रहता है।
Show hand|Montrer|Mostrar|हाथ दिखाएँ
Pinch|Pince|Pellizca|चुटकी
Let go|Lâche|Suelta|छोड़ें
Practice complete. That is how you stop.|Entraînement terminé. C'est ainsi qu'on arrête.|Práctica terminada. Así se para.|अभ्यास पूरा। ऐसे ही रोकते हैं।
Show one hand to the camera|Montre une main à la caméra|Enseña una mano a la cámara|कैमरे को एक हाथ दिखाएँ
Hold it inside the white frame in the camera picture.|Garde-la dans le cadre blanc de l'image.|Mantenla dentro del marco blanco de la imagen.|उसे तस्वीर के सफ़ेद घेरे के अंदर रखें।
The robot is working|Le robot travaille|El robot está trabajando|रोबोट काम कर रहा है
Relax your hand and wait. It will follow you again in a moment.|Détends ta main et attends. Il te suivra dans un instant.|Relaja la mano y espera. Enseguida te seguirá.|हाथ ढीला छोड़ें और रुकें। वह अभी फिर पीछे चलेगा।
Last one: spread your hand wide|Dernière étape : ouvre grand la main|Lo último: abre bien la mano|आख़िरी: हाथ पूरा खोलें
All five fingers apart. This stops the robot at any time.|Les cinq doigts écartés. Cela arrête le robot à tout moment.|Los cinco dedos separados. Esto para el robot en cualquier momento.|पाँचों उँगलियाँ अलग। इससे रोबोट कभी भी रुक जाता है।
You are drawing|Tu dessines|Estás dibujando|आप चित्र बना रहे हैं
Open your fingers to lift the pen.|Ouvre les doigts pour lever le stylo.|Abre los dedos para levantar el bolígrafo.|पेन उठाने के लिए उँगलियाँ खोलें।
Pinch and draw|Pince et dessine|Pellizca y dibuja|चुटकी बनाकर चित्र बनाएँ
Keep your fingers together and move your hand. The pen follows your line.|Garde les doigts serrés et bouge la main. Le stylo suit ton trait.|Mantén los dedos juntos y mueve la mano. El bolígrafo sigue tu trazo.|उँगलियाँ मिलाए रखें और हाथ चलाएँ। पेन आपकी रेखा के पीछे चलता है।
Pinch to put the pen back|Pince pour ranger le stylo|Pellizca para guardar el bolígrafo|पेन वापस रखने के लिए चुटकी बनाएँ
It goes into its own place in the stand.|Il retourne à sa place dans le porte-stylos.|Vuelve a su sitio en el portalápices.|वह स्टैंड में अपनी जगह पर जाएगा।
Move over the paper|Va au-dessus de la feuille|Ve sobre el papel|काग़ज़ के ऊपर जाएँ
Or move over the pen stand to put the pen back.|Ou au-dessus du porte-stylos pour ranger le stylo.|O sobre el portalápices para guardar el bolígrafo.|या पेन वापस रखने के लिए स्टैंड के ऊपर जाएँ।
Open your fingers to pour|Ouvre les doigts pour verser|Abre los dedos para verter|डालने के लिए उँगलियाँ खोलें
The robot tips the cup over the glass.|Le robot penche la tasse au-dessus du verre.|El robot inclina la taza sobre el vaso.|रोबोट कप को गिलास के ऊपर झुकाता है।
Wipe the wet patch|Essuie la flaque|Limpia la mancha|गीली जगह पोंछें
Keep pinching and move your hand over it. The sponge goes down by itself.|Garde les doigts serrés et passe dessus. L'éponge descend toute seule.|Mantén el pellizco y pasa por encima. La esponja baja sola.|चुटकी बनाए रखें और हाथ उसके ऊपर चलाएँ। स्पंज अपने आप नीचे जाता है।
Carry {a:le} to its place|Porte {a:le} à sa place|Lleva {a:el} a su sitio|{a:o} को उसकी जगह ले जाएँ
Keep pinching and move your hand. The label on the table shows where it will go.|Garde les doigts serrés et bouge la main. L'étiquette sur la table montre l'endroit.|Mantén el pellizco y mueve la mano. La etiqueta en la mesa muestra dónde irá.|चुटकी बनाए रखें और हाथ चलाएँ। मेज़ पर लिखा दिखाता है कि वह कहाँ जाएगी।
Open your fingers to let go|Ouvre les doigts pour lâcher|Abre los dedos para soltar|छोड़ने के लिए उँगलियाँ खोलें
Pinch to press|Pince pour appuyer|Pellizca para pulsar|दबाने के लिए चुटकी बनाएँ
Pinch to grab {a:le}|Pince pour prendre {a:le}|Pellizca para coger {a:el}|{a:o} को पकड़ने के लिए चुटकी बनाएँ
Touch your thumb with your first finger and hold for a moment.|Touche ton pouce avec l'index et garde un instant.|Toca el pulgar con el índice y aguanta un momento.|अँगूठे को पहली उँगली से छुएँ और थोड़ी देर रुकें।
Move your hand to an object|Va vers un objet|Ve hacia un objeto|हाथ को किसी चीज़ के ऊपर ले जाएँ
Move your hand over a key|Va au-dessus d'une touche|Ve sobre una tecla|हाथ को किसी बटन के ऊपर ले जाएँ
Left and right moves sideways. Down brings the robot towards you.|Gauche et droite : de côté. En bas : le robot vient vers toi.|Izquierda y derecha: de lado. Abajo: el robot viene hacia ti.|दाएँ-बाएँ से बगल में। नीचे लाने से रोबोट आपकी ओर आता है।
Practise|S'entraîner|Practicar|अभ्यास
Skip practice|Passer|Saltar|अभ्यास छोड़ें
This browser has no voice for this language. Windows can add one under Settings, Time and language, Speech.|Ce navigateur n'a pas de voix pour cette langue. Windows peut en ajouter une : Paramètres, Heure et langue, Voix.|Este navegador no tiene voz para este idioma. Windows puede añadir una en Configuración, Hora e idioma, Voz.|इस ब्राउज़र में इस भाषा की आवाज़ नहीं है। Windows में Settings, Time and language, Speech से जोड़ सकते हैं।
Done.|C'est fait.|Hecho.|हो गया।
Opening gripper|J'ouvre la pince|Abro la pinza|पकड़ खोल रहा हूँ
Gripping|Je saisis|Agarro|पकड़ रहा हूँ
Letting go|Je lâche|Suelto|छोड़ रहा हूँ
Lowering|Je descends|Bajo|नीचे जा रहा हूँ
Lifting|Je lève|Levanto|उठा रहा हूँ
Moving away|Je m'écarte|Me aparto|हट रहा हूँ
Moving|Je me déplace|Me muevo|चल रहा हूँ
Drawing|Je dessine|Dibujo|चित्र बना रहा हूँ
Playing|Je joue|Toco|बजा रहा हूँ
Writing|J'écris|Escribo|लिख रहा हूँ
Pressing|J'appuie|Pulso|दबा रहा हूँ
Making a fist|Je ferme la main|Cierro la mano|मुट्ठी बना रहा हूँ
Pouring|Je verse|Vierto|डाल रहा हूँ
Wiping|J'essuie|Limpio|पोंछ रहा हूँ
Looking|Je regarde|Miro|देख रहा हूँ
Waving|Je fais signe|Saludo|हाथ हिला रहा हूँ
Dancing|Je danse|Bailo|नाच रहा हूँ
Scanning the table|Je scanne la table|Exploro la mesa|मेज़ स्कैन कर रहा हूँ
Work only from the arm's camera|Travailler seulement avec la caméra du bras|Trabajar solo con la cámara del brazo|सिर्फ़ बाँह के कैमरे से काम करें
What the arm's camera found|Ce que la caméra du bras a trouvé|Lo que encontró la cámara del brazo|बाँह के कैमरे को क्या मिला
What the robot recognises|Ce que le robot reconnaît|Lo que reconoce el robot|रोबोट क्या पहचानता है
The robot works from this camera|Le robot travaille avec cette caméra|El robot trabaja con esta cámara|रोबोट इसी कैमरे से काम कर रहा है
{n} mm off, {m} % match|écart {n} mm, accord {m} %|a {n} mm, coincide {m} %|{n} मिमी का फ़र्क़, {m} % मेल
Not found|Pas trouvé|No encontrado|नहीं मिला
Not connected. Trying again.|Pas de connexion. Nouvel essai.|Sin conexión. Reintentando.|संपर्क नहीं है। फिर कोशिश हो रही है।
Stopped|Arrêté|Parado|रुका हुआ
Understanding|Je réfléchis|Pensando|समझ रहा हूँ
{s}, {n} cm from {z:le}|{s}, à {n} cm {z:du}|{s}, a {n} cm {z:del}|{s}, {z:o} से {n} सेमी दूर
Looking for your hand|Je cherche ta main|Busco tu mano|आपका हाथ ढूँढ रहा हूँ
Held back by {z:le}|Retenu par {z:le}|Frenado por {z:el}|{z:o} की वजह से रुका
Following you with {a:le}|Je te suis avec {a:le}|Te sigo con {a:el}|{a:o} के साथ आपके पीछे
Following you|Je te suis|Te sigo|आपके पीछे चल रहा हूँ
Holding {a:le}|Je tiens {a:le}|Sujeto {a:el}|हाथ में {a}
Ready|Prêt|Listo|तैयार
Ready. The language model is loading.|Prêt. Le modèle de langage se charge.|Listo. El modelo de lenguaje se está cargando.|तैयार। भाषा मॉडल लोड हो रहा है।
Stopped by your palm|Arrêté par ta paume|Parado por tu palma|आपकी हथेली ने रोका
Stopped by your voice|Arrêté par ta voix|Parado por tu voz|आपकी आवाज़ ने रोका
Stopped: camera lost|Arrêté : caméra perdue|Parado: cámara perdida|रुका: कैमरा बंद हो गया
Stopped: too close|Arrêté : trop près|Parado: demasiado cerca|रुका: बहुत पास
Lower your hand first.|Baisse d'abord la main.|Baja primero la mano.|पहले हाथ नीचे करें।
The motion is cancelled. Hold the button for one second to continue.|Le mouvement est annulé. Garde le bouton appuyé une seconde pour continuer.|El movimiento se ha cancelado. Mantén el botón un segundo para seguir.|काम रद्द हो गया। जारी रखने के लिए बटन एक सेकंड दबाए रखें।
Ready again.|De nouveau prêt.|Listo otra vez.|फिर से तैयार।
Give a new command.|Donne une nouvelle commande.|Da una orden nueva.|नया आदेश दें।
Hold a thumbs up to go on.|Garde le pouce levé pour continuer.|Mantén el pulgar arriba para seguir.|आगे बढ़ने के लिए अँगूठा ऊपर रखें।
Or hold here|Ou garde appuyé ici|O mantén pulsado aquí|या यहाँ दबाए रखें
Thumbs up seen|Pouce levé|Pulgar arriba|अँगूठा ऊपर
Or hold a thumbs up for the next scene|Ou garde le pouce levé pour la scène suivante|O mantén el pulgar arriba para la siguiente escena|या अगले दृश्य के लिए अँगूठा ऊपर रखें
Nothing moves until you give the sign.|Rien ne bouge tant que tu ne fais pas le signe.|Nada se mueve hasta que hagas la señal.|जब तक आप इशारा नहीं करते, कुछ नहीं हिलेगा।
Good. Now relax your hand|Bien. Détends ta main|Bien. Relaja la mano|अच्छा। अब हाथ ढीला करें
The robot follows it again.|Le robot la suit de nouveau.|El robot la sigue de nuevo.|रोबोट फिर से उसके पीछे चलेगा।
Pinch to take hold again|Pince pour reprendre|Pellizca para volver a sujetar|फिर से पकड़ने के लिए चुटकी बनाएँ
Then open your fingers where {a:le} should go.|Puis ouvre les doigts là où {a:le} doit aller.|Luego abre los dedos donde debe ir {a:el}.|फिर उँगलियाँ वहाँ खोलें जहाँ {a:o} को रखना है।
Hold to resume|Garder appuyé pour reprendre|Mantener para continuar|जारी रखने के लिए दबाए रखें
Hold to resume hand control|Garder appuyé pour reprendre avec la main|Mantener para seguir con la mano|हाथ से जारी रखने के लिए दबाए रखें
Resume first|Reprends d'abord|Continúa primero|पहले जारी रखें
The robot is moving. You can still ask or say stop.|Le robot bouge. Tu peux poser une question ou dire stop.|El robot se mueve. Puedes preguntar o decir para.|रोबोट चल रहा है। आप सवाल पूछ सकते हैं या रुको कह सकते हैं।
Tell the robot what to do, or ask it something|Dis au robot quoi faire, ou pose une question|Dile al robot qué hacer, o pregúntale algo|रोबोट को काम बताएँ, या कुछ पूछें
Demo running|Démo en cours|Demo en marcha|डेमो चल रहा है
Watch demo|Voir la démo|Ver la demo|डेमो देखें
Open your fingers|Ouvre les doigts|Abre los dedos|उँगलियाँ खोलें
Your time, and the time for a star|Ton temps, et le temps pour une étoile|Tu tiempo y el tiempo para una estrella|आपका समय, और सितारे का समय
{n}. Closest to {z:le}: {m} cm.|{n}. Au plus près {z:du} : {m} cm.|{n}. Lo más cerca {z:del}: {m} cm.|{n}। {z:o} से सबसे कम दूरी: {m} सेमी।
New best time!|Nouveau record !|¡Nuevo récord!|नया रिकॉर्ड!
Finished|Terminé|Terminado|पूरा
Under {n}|Moins de {n}|Menos de {n}|{n} से कम
Mistakes: {n}|Erreurs : {n}|Errores: {n}|गलतियाँ: {n}
No mistakes|Sans erreur|Sin errores|कोई गलती नहीं
Best {n}|Record {n}|Récord {n}|रिकॉर्ड {n}
{n} of 3 stars|{n} étoiles sur 3|{n} de 3 estrellas|3 में से {n} सितारे
That did not work.|Cela n'a pas marché.|No ha funcionado.|यह नहीं हो पाया।
Not yet.|Pas encore.|Todavía no.|अभी नहीं।
The speech model is not installed|Le modèle vocal n'est pas installé|El modelo de voz no está instalado|आवाज़ का मॉडल इंस्टॉल नहीं है
Microphone problem|Problème de micro|Problema de micrófono|माइक की समस्या
Loading the speech model|Chargement du modèle vocal|Cargando el modelo de voz|आवाज़ का मॉडल लोड हो रहा है
Listening. Click to turn off.|J'écoute. Clique pour arrêter.|Escuchando. Haz clic para apagar.|सुन रहा हूँ। बंद करने के लिए क्लिक करें।
Stop sign seen|Signe stop vu|Señal de alto vista|रुकने का इशारा दिखा
Pinched|Doigts serrés|Pellizco|चुटकी
Following your hand|Je suis ta main|Sigo tu mano|आपके हाथ के पीछे
No hand in the picture|Pas de main dans l'image|No hay mano en la imagen|तस्वीर में हाथ नहीं है
Open palm stops the robot|La paume ouverte arrête le robot|La palma abierta para el robot|खुली हथेली रोबोट को रोकती है
Starting camera|Démarrage de la caméra|Encendiendo la cámara|कैमरा शुरू हो रहा है
`
  .trim()
  .split('\n')
  .map(l => l.split('|'));
const COLUMN = {fr: 1, es: 2, hi: 3},
  dictionary = new Map(WORDS.map(w => [w[0], w])),
  missing = new Set();
let lang = 'en',
  forms = {};

export function names(name, form = '') {
  const n = forms[String(name).toLowerCase()],
    f = form.toLowerCase(),
    out = !n ? (lang === 'en' && f ? 'the ' : '') + name : (n[f] ?? n['']);
  return form && form[0] !== f[0] ? out[0].toUpperCase() + out.slice(1) : out;
}
export function t(text, vars) {
  if (!text) return '';
  let s = text;
  const c = COLUMN[lang];
  if (c) {
    const w = dictionary.get(text);
    if (w) s = w[c];
    else if (!missing.has(text)) {
      missing.add(text);
      if (location.hash === '#debug') console.debug('Not translated:', text);
    }
  }
  return vars
    ? s.replace(/\{(\w)(?::(\w+))?\}/g, (all, k, f) =>
        vars[k] === undefined
          ? all
          : 'abz'.includes(k)
            ? names(vars[k], f || '')
            : c && c < 3 && 'nm'.includes(k)
              ? String(vars[k]).replace('.', ',')
              : vars[k],
      )
    : s;
}
// More lines for the table, in the same form.
export function learn(lines) {
  for (const l of lines) dictionary.set(l.split('|')[0], l.split('|'));
}
export function setLanguage(to, table) {
  lang = to;
  forms = table || {};
  document.documentElement.lang = to;
  for (const e of document.querySelectorAll('[data-t]')) e.textContent = t(e.dataset.t);
  for (const e of document.querySelectorAll('[title],[aria-label]'))
    for (const a of ['title', 'aria-label'])
      if (e.hasAttribute(a) && !e.closest('#worlds')) {
        const k = 'en' + a;
        e[k] ??= e.getAttribute(a);
        if (dictionary.has(e[k])) e.setAttribute(a, t(e[k]));
      }
}
