"""Interface languages. The code and the English text stay as they are; when another language is
picked, every text Qt shows (labels, buttons, tooltips, lists, logs) is looked up here on its way
to the screen. Names from the game (weapons, skins, camos) are never translated."""
import locale, re

LANGUAGES = (("en", "English"), ("es", "Español"))

ES = {
    # header, sidebar, pills
    "  Search everything      Ctrl+K": "  Buscar todo      Ctrl+K",
    "Weapons, operators, skins and camos in one search": "Armas, operadores, skins y camos en una sola búsqueda",
    "Queue": "Cola",
    "Exports lined up: click to start them or edit the list": "Exportaciones en fila: clic para empezarlas o editar la lista",
    "Game files not loaded": "Archivos del juego sin cargar",
    "Click to load (or reload) the game files with Cordycep": "Clic para cargar (o recargar) los archivos del juego con Cordycep",
    "Saluki · idle": "Saluki · en espera",
    "Open the export folder": "Abrir la carpeta de exportación",
    "Blender · not linked": "Blender · sin enlazar",
    "Open Blender with the Furious Auto Exporter add-on to link it": "Abre Blender con el add-on de Furious Auto Exporter para enlazarlo",
    "When on, whatever you export in Saluki yourself is picked up: weapon parts are merged and models go straight to Blender":
        "Si está activo, lo que exportes tú en Saluki se recoge solo: las piezas del arma se unen y los modelos van directo a Blender",
    "Auto-send · on": "Envío automático · sí",
    "Auto-send · off": "Envío automático · no",
    "Quick guide": "Guía rápida",
    "How to export weapons and skins and make first-person renders": "Cómo exportar armas y skins y hacer renders en primera persona",
    "Update available": "Actualización disponible",
    "Weapons": "Armas", "Camos": "Camos", "Characters": "Personajes", "Exports": "Exportados", "Studio": "Studio",
    "Settings": "Ajustes", "Support the project": "Apoya el proyecto",
    "CREATE": "CREAR",
    "LOCATION": "LUGAR",
    "Studio (no map)": "Estudio (sin mapa)",
    "Put the weapon or operator inside a map you exported in Maps. It stands where the map's camera stands, looking the same way.":
        "Pon el arma o el operador dentro de un mapa que exportaste en Mapas. Queda donde está la cámara del mapa, mirando hacia el mismo lado.",
    "Taking a picture for the map's card...": "Tomando una foto para la tarjeta del mapa...",
    "The game files are loaded: weapons and skins can be exported. Click to reload them.":
        "Los archivos del juego están cargados: ya puedes exportar armas y skins. Haz clic para recargarlos.",
    "Cordycep is loading the game files. Exports wait until it finishes.":
        "Cordycep está cargando los archivos del juego. Las exportaciones esperan a que termine.",
    "The game files are not loaded, so Saluki can't see the models. Click to load them with Cordycep (check its folder in Settings if this keeps failing).":
        "Los archivos del juego no están cargados, así que Saluki no ve los modelos. Haz clic para cargarlos con Cordycep (si sigue fallando, revisa su carpeta en Ajustes).",
    "Models go straight into this open Blender.": "Los modelos entran directo a este Blender abierto.",
    "No Blender with the add-on is open: exports open a new Blender. Open Blender yourself to send models into it instead.":
        "No hay un Blender abierto con el add-on: cada exportación abre uno nuevo. Abre tú Blender para mandar los modelos a ese.",
    "Your game and tools. A green step is ready; a red one needs a look.": "Tu juego y tus herramientas. Un paso en verde está listo; uno en rojo necesita revisión.",
    "Save and update the add-on": "Guardar y actualizar el add-on", "Language": "Idioma",
    "The launcher restarts in the language you pick.": "El launcher se reinicia en el idioma que elijas.",
    "Maps": "Mapas", "MAPS": "MAPAS", "Pick a map": "Elige un mapa", "TEXTURES": "TEXTURAS",
    "Search maps (Shipment, Shoothouse...)": "Buscar mapas (Shipment, Shoothouse...)",
    "1K textures (light, fits any GPU)": "Texturas 1K (ligero, cabe en cualquier tarjeta)",
    "2K textures (sharper, needs 10 GB+ of GPU memory)": "Texturas 2K (más nítido, necesita 10 GB o más de memoria de video)",
    "The first export reads the game files (a few minutes). After that a map takes about a minute and opens in Blender ready to render: the map's own sky and sun, in metres, so weapons sent at 0.011 fit. Needs Blender 5.":
        "La primera exportación lee los archivos del juego (unos minutos). Después cada mapa tarda como un minuto y se abre en Blender listo para renderizar: con el cielo y el sol del propio mapa, en metros, para que las armas enviadas a 0.011 cuadren. Necesita Blender 5.",
    "Export and open in Blender": "Exportar y abrir en Blender", "Export again": "Exportar de nuevo",
    "Open in Blender": "Abrir en Blender", "Already exported: open it in Blender.": "Ya está exportado: ábrelo en Blender.",
    "Not exported yet.": "Todavía no se exporta.",
    "No maps found. Check the game folder in Settings.": "No se encontraron mapas. Revisa la carpeta del juego en Ajustes.",
    "Maps need Blender 5 or later. Install it and pick it in Settings.": "Los mapas necesitan Blender 5 o más nuevo. Instálalo y elígelo en Ajustes.",
    "Opening Blender...": "Abriendo Blender...", "Open folder": "Abrir carpeta",
    "Exporting the map (the first one also reads the whole game: about 7 minutes)...":
        "Exportando el mapa (el primero también lee todo el juego: unos 7 minutos)...",
    "Building the Blender scene...": "Armando la escena de Blender...",
    "GrayWolf is not installed": "GrayWolf no está instalado",
    "Maps need Blender 5.0 or newer": "Los mapas necesitan Blender 5.0 o más nuevo",
    "The GrayWolf download is damaged. Try again.": "La descarga de GrayWolf está dañada. Inténtalo de nuevo.",
    "GrayWolf reads the map from the game files. The first time it reads the whole game, which takes a few minutes.":
        "GrayWolf lee el mapa de los archivos del juego. La primera vez lee todo el juego y tarda unos minutos.",
    "Saluki · waiting for export": "Saluki · esperando la exportación",
    "Saluki · exported": "Saluki · exportado",
    "Saluki · export failed": "Saluki · falló la exportación",
    "Saluki · could not use the export": "Saluki · no se pudo usar la exportación",
    "Game files loaded": "Archivos del juego cargados",
    "Loading game files...": "Cargando archivos del juego...",
    "Cordycep closed, click to load again": "Cordycep se cerró, clic para cargar de nuevo",
    "Game files: failed, click to retry": "Archivos del juego: falló, clic para reintentar",
    "no Blender": "sin Blender",
    "Remove": "Quitar", "Clear the queue": "Vaciar la cola", "Stop after the current one": "Parar después de la actual",
    "Note: the game files are not loaded yet; Saluki needs them.": "Ojo: los archivos del juego aún no están cargados; Saluki los necesita.",
    "A newer name list was downloaded. It is used the next time you open the launcher.":
        "Se descargó una lista de nombres más nueva. Se usará la próxima vez que abras el launcher.",
    "The launcher restarts by itself when it is done.": "El launcher se reinicia solo cuando termine.",
    "Opening Blender...": "Abriendo Blender...",
    "Opening Blender with the scene...": "Abriendo Blender con la escena...",
    "Blender renders in the background; this can take a few minutes.": "Blender renderiza en segundo plano; puede tardar unos minutos.",
    "Saved a picture of the weapon for its card.": "Se guardó una foto del arma para su tarjeta.",
    "Sent to your open Blender": "Enviado a tu Blender abierto",
    "Building the scene in your Blender...": "Armando la escena en tu Blender...",
    "No Blender found. Pick one in Settings.": "No se encontró Blender. Elige uno en Ajustes.",
    "Blender could not build the scene": "Blender no pudo armar la escena",
    "Blender refused the model": "Blender rechazó el modelo",
    "Blender could not render": "Blender no pudo renderizar",
    "Render cancelled": "Render cancelado",
    "Saved": "Guardado", "Cancel": "Cancelar", "Cancelled": "Cancelado", "Cancelling...": "Cancelando...", "Done": "Listo",
    "Language": "Idioma", "Working...": "Trabajando...", "Too old": "Muy viejo",
    "Language: the launcher restarts in the other language": "Idioma: el launcher se reinicia en el otro idioma",
    # weapons
    "Search by in-game name or codename (Nightshade, spier9)": "Busca por nombre del juego o codename (Nightshade, spier9)",
    "Your favorite weapons (star one in the panel on the right, or Ctrl+D in Ctrl+K)":
        "Tus armas favoritas (márcala con la estrella del panel derecho, o Ctrl+D en Ctrl+K)",
    "No weapon matches that search.": "Ningún arma coincide con esa búsqueda.",
    "Pick a weapon": "Elige un arma",
    "Builds the weapon with the parts of one of its blueprints. You can still change any part below.":
        "Arma el arma con las piezas de uno de sus blueprints. Aún puedes cambiar cualquier pieza abajo.",
    "Camos you exported with Saluki (camos folder). Applied in Blender.": "Camos que exportaste con Saluki (carpeta camos). Se aplican en Blender.",
    "1 Load": "1 Cargar", "2 Export in Saluki": "2 Exportar en Saluki", "3 Merge": "3 Unir", "4 Blender": "4 Blender",
    "Line up several weapons and skins, then export them all in one Saluki session":
        "Pon en fila varias armas y skins, y expórtalas todas en una sola sesión de Saluki",
    "Base weapon (pick the parts)": "Arma base (elige las piezas)",
    "FIND A WEAPON": "BUSCA UN ARMA", "ATTACHMENTS": "ACCESORIOS", "BLUEPRINT": "BLUEPRINT", "CAMO": "CAMO",
    "FAVORITES": "FAVORITOS", "RECENT": "RECIENTES", "MISSING": "FALTA", "INCLUDE": "INCLUIR",
    "All": "Todas", "Assault": "Asalto", "Battle": "Batalla", "Marksman": "Tirador", "Sniper": "Sniper",
    "Shotgun": "Escopeta", "Pistol": "Pistola", "Launcher": "Lanzador", "Melee": "Cuerpo a cuerpo",
    "Assault Rifle": "Fusil de asalto", "Battle Rifle": "Fusil de batalla", "Marksman Rifle": "Fusil de tirador",
    "Sniper Rifle": "Fusil de francotirador",
    "None": "Ninguno", "Receiver": "Cuerpo", "Barrel": "Cañón", "Magazine": "Cargador", "Grip": "Empuñadura",
    "Stock": "Culata", "Optic": "Mira", "Muzzle": "Bocacha", "Underbarrel": "Bajo el cañón", "Handguard": "Guardamanos",
    "Bolt": "Cerrojo", "Laser": "Láser", "Trigger": "Gatillo",
    "Export and send to Blender": "Exportar y mandar a Blender",
    "Export only (.cast)": "Solo exportar (.cast)",
    "Add to queue": "Agregar a la cola",
    "Remove from favorites": "Quitar de favoritos", "Add to favorites": "Agregar a favoritos",
    "Progress shows up here.": "Aquí aparece el progreso.",
    # export flow
    "Loading the weapon's game files": "Cargando los archivos del arma",
    "Waiting for your export in Saluki": "Esperando tu exportación en Saluki",
    "Merging parts": "Uniendo piezas", "Sending to Blender": "Mandando a Blender",
    "Loading the operator's game files": "Cargando los archivos del operador",
    "Waiting for the common game files to finish loading...": "Esperando a que terminen de cargar los archivos comunes...",
    "No .cast files arrived from Saluki": "No llegó ningún .cast de Saluki",
    "Opening Blender with the model...": "Abriendo Blender con el modelo...",
    "Using the Cordycep that is already open": "Usando el Cordycep que ya está abierto",
    "Another Cordycep is already running; the launcher will use that one.": "Ya hay otro Cordycep abierto; el launcher usará ese.",
    # camos
    "Search camos by name, weapon or codename": "Busca camos por nombre, arma o codename",
    "In Saluki, search rex_camo_ and export the camos you want (Load camos must be on).\nThey show up here and in Blender's Apply Camo list.":
        "En Saluki busca rex_camo_ y exporta las camos que quieras (Load camos debe estar activado).\nAparecen aquí y en la lista Apply Camo de Blender.",
    "Open the camos folder": "Abrir la carpeta de camos", "Pick a camo": "Elige una camo",
    "Give it its in-game name": "Ponle su nombre del juego", "Save name": "Guardar nombre", "Use on weapon": "Usar en el arma",
    "Animated": "Animada", "Named": "Con nombre", "Unnamed": "Sin nombre", "No camos yet": "Aún no hay camos",
    "ANIMATED": "ANIMADA", "CAMOS": "CAMOS",
    # characters
    "Search operators (Price, Blackwell, Milsim...)": "Busca operadores (Price, Blackwell, Milsim...)",
    "Pick an operator": "Elige un operador", "Head": "Cabeza",
    "First-person arms (for FPP renders)": "Brazos en primera persona (para renders FPP)",
    "Base": "Base", "Rare": "Raro", "Epic": "Épico", "Legendary": "Legendario", "Ultra": "Ultra",
    "Code": "Code", "Infected": "Infectado", "CHARACTERS": "PERSONAJES", "OPERATOR": "OPERADOR", "SKIN": "SKIN",
    # exports
    "just now": "justo ahora", "Search your exports": "Busca en tus exportados",
    "Weapons and skins you export show up here, ready to open in Blender again.":
        "Las armas y skins que exportes aparecen aquí, listas para abrirlas otra vez en Blender.",
    "Pick an export": "Elige una exportación", "Remove from library": "Quitar de la biblioteca",
    "Only takes it off this list. The files stay on disk.": "Solo lo quita de esta lista. Los archivos se quedan en el disco.",
    "Show in folder": "Mostrar en la carpeta", "Open in Blender": "Abrir en Blender", "Skins": "Skins",
    "Nothing exported yet": "Aún no has exportado nada", "EXPORTS": "EXPORTADOS",
    # palette
    "Weapon": "Arma", "Operator": "Operador", "Skin": "Skin", "Camo": "Camo",
    "Search weapons, operators, skins and camos": "Busca armas, operadores, skins y camos",
    "↑↓ to move · Enter to open · Ctrl+D to star · Esc to close": "↑↓ para moverte · Enter para abrir · Ctrl+D para marcar · Esc para cerrar",
    "Type to search everything. Star things with Ctrl+D.": "Escribe para buscar todo. Marca favoritos con Ctrl+D.",
    "Nothing matches that.": "Nada coincide con eso.",
    # setup
    "Game folder": "Carpeta del juego", "Browse": "Buscar", "Call of Duty HQ folder": "Carpeta de Call of Duty HQ",
    "Dump again": "Volver a hacer dump", "Close the game and Steam first, and go offline.": "Cierra antes el juego y Steam, y desconéctate de internet.",
    "Saluki (Saluki.exe)": "Saluki (Saluki.exe)",
    "The Furious Auto Exporter add-on is installed into the selected Blender. Other add-ons stay untouched.":
        "El add-on de Furious Auto Exporter se instala en el Blender elegido. Tus otros add-ons no se tocan.",
    "Back": "Atrás", "Install add-on and finish": "Instalar add-on y terminar", "Looking for Blender...": "Buscando Blender...",
    "Dumping, keep the game closed...": "Haciendo dump, deja el juego cerrado...", "Dumping the game": "Haciendo dump del juego",
    "Keep Call of Duty and Steam closed. This can take a few minutes.": "Deja Call of Duty y Steam cerrados. Puede tardar unos minutos.",
    "Installing add-on...": "Instalando add-on...", "Installing the Blender add-on": "Instalando el add-on de Blender",
    "Furious Auto Exporter is being added to Blender. Your other add-ons stay untouched.":
        "Furious Auto Exporter se está agregando a Blender. Tus otros add-ons no se tocan.",
    "Choose file": "Elegir archivo", "Choose folder": "Elegir carpeta", "Let's get you set up": "Vamos a configurarte",
    "Point the launcher at your game and tools once. Everything else, including the Blender add-on, is installed for you.":
        "Indícale al launcher tu juego y tus herramientas una sola vez. Todo lo demás, incluido el add-on de Blender, se instala solo.",
    "Tip: close Steam and go offline before dumping. The launcher loads the common files for you on start.":
        "Tip: cierra Steam y desconéctate antes del dump. El launcher carga los archivos comunes solo al iniciar.",
    "Export folder the launcher watches": "Carpeta de exportación que vigila el launcher",
    "Recommended Saluki settings: Cast models, PNG images in material folders, material info on.":
        "Ajustes recomendados de Saluki: modelos Cast, imágenes PNG en carpetas de material, material info activado.",
    "Dump finished": "Dump terminado", "Pick the folder that has cod.exe.": "Elige la carpeta que tiene cod.exe.",
    "Found": "Encontrado", "Not a Call of Duty HQ folder": "No es una carpeta de Call of Duty HQ", "Ready": "Listo",
    "Cordycep.CLI.exe not found": "No se encontró Cordycep.CLI.exe", "Add-on installed": "Add-on instalado",
    "Install failed": "Falló la instalación", "Multiplayer (cod26)": "Multijugador (cod26)", "Campaign (sp26)": "Campaña (sp26)",
    "Saluki.exe not found": "No se encontró Saluki.exe", "Check the export folder": "Revisa la carpeta de exportación",
    "No Blender 4.2 or newer found": "No se encontró Blender 4.2 o más nuevo",
    # studio
    "Your render shows up here": "Aquí aparece tu render",
    "First person: arms and weapon from the eye. Full character: the operator's whole body holding the weapon in the same pose.":
        "Primera persona: brazos y arma desde el ojo. Personaje completo: el cuerpo entero del operador sosteniendo el arma en la misma pose.",
    "First person": "Primera persona", "Full character": "Personaje completo",
    "Merged weapons from your Exports library": "Armas unidas de tu biblioteca de Exportados",
    "Camos you exported with Saluki": "Camos que exportaste con Saluki",
    "Skins from your Exports library (body and head)": "Skins de tu biblioteca de Exportados (cuerpo y cabeza)",
    "First-person arms: an operator's rex_vm_arms_* or the default viewhands": "Brazos en primera persona: los rex_vm_arms_* de un operador o los viewhands por defecto",
    "The weapon's animations you exported with Saluki": "Las animaciones del arma que exportaste con Saluki",
    "Get its animations from Saluki": "Traer sus animaciones de Saluki",
    "Furious FPP: your own first-person setup. Game view: from the eye like in the game. Showcase: weapon on the right, room on the left for a face or title.":
        "Furious FPP: tu propio setup en primera persona. Vista del juego: desde el ojo como en el juego. Showcase: arma a la derecha, espacio a la izquierda para una cara o título.",
    "Furious look: sky HDRI, key and white rim light, Filmic High Contrast. Studio dark: black background with key, rim and fill lights":
        "Look Furious: HDRI de cielo, luz principal y borde blanco, Filmic High Contrast. Estudio oscuro: fondo negro con luz principal, de borde y de relleno",
    "Transparent background (PNG)": "Fondo transparente (PNG)",
    "Preview renders fast with Eevee; Final uses Cycles with 256 samples": "Vista previa renderiza rápido con Eevee; Final usa Cycles con 256 samples",
    "Final (Cycles)": "Final (Cycles)", "Draft (Cycles, 64 samples)": "Borrador (Cycles, 64 samples)", "Preview (Eevee, fast)": "Vista previa (Eevee, rápido)",
    "Builds the scene in your linked Blender (or opens a new one) to tweak it by hand":
        "Arma la escena en tu Blender enlazado (o abre uno nuevo) para retocarla a mano",
    "Render picture": "Renderizar imagen", "Render video": "Renderizar video",
    "Renders in the background and saves a PNG in the renders folder": "Renderiza en segundo plano y guarda un PNG en la carpeta renders",
    "Renders the whole animation as an MP4 (for reels pick 9:16)": "Renderiza toda la animación como MP4 (para reels elige 9:16)",
    "Open the renders folder": "Abrir la carpeta de renders", "No camo": "Sin camo",
    "First-person scenes from what you already exported: pick the pieces, then open them in Blender or render straight away.":
        "Escenas en primera persona con lo que ya exportaste: elige las piezas y ábrelas en Blender o renderiza directo.",
    "Export a skin first (Characters page)": "Primero exporta una skin (página Personajes)",
    "No arms exported yet (search viewhands or rex_vm_arms in Saluki)": "Aún no hay brazos exportados (busca viewhands o rex_vm_arms en Saluki)",
    "Export a weapon first (Weapons page); it shows up here.": "Primero exporta un arma (página Armas); aparece aquí.",
    "Pick a moving pose (reload, inspect, sprint...) for a video": "Elige una pose con movimiento (recargar, inspeccionar, correr...) para un video",
    "YouTube / wallpaper": "YouTube / fondo de pantalla", "Reels, TikTok, Shorts": "Reels, TikTok, Shorts",
    "Square post": "Post cuadrado", "Instagram portrait": "Vertical de Instagram",
    "SHOT": "TOMA", "WEAPON": "ARMA", "ARMS": "BRAZOS", "POSE": "POSE", "CAMERA": "CÁMARA", "LIGHT": "LUZ",
    "FORMAT": "FORMATO", "QUALITY": "CALIDAD",
    "Furious FPP": "Furious FPP", "Game view": "Vista del juego", "Showcase (room on the left)": "Showcase (espacio a la izquierda)",
    "Furious look (sky + rim light)": "Look Furious (cielo + luz de borde)", "Studio dark": "Estudio oscuro", "Outdoor light": "Luz exterior",
    "Idle": "Reposo", "Idle (active)": "Reposo (activo)", "Inspect (empty)": "Inspeccionar (vacía)", "Inspect": "Inspeccionar",
    "Fast reload (empty)": "Recarga rápida (vacía)", "Fast reload": "Recarga rápida", "Reload (empty)": "Recargar (vacía)",
    "Reload": "Recargar", "Tactical sprint": "Sprint táctico", "Sprint": "Correr", "Jog": "Trotar", "Walk": "Caminar",
    "First raise": "Primera vez que la sacas", "Raise": "Sacar", "Put away": "Guardar", "Fidget": "Jugar con el arma",
    "Small fidget": "Jugar con el arma (corto)", "Fire (last shot)": "Disparar (último tiro)", "Fire": "Disparar",
    "Aim down sights": "Apuntar (ADS)", "Default arms": "Brazos por defecto",
    "Animated camo in videos": "Camo animada en los videos",
    "Mastery camos shimmer like in game. A still pose becomes a 3 second clip.":
        "Las camos mastery brillan como en el juego. Una pose quieta se vuelve un clip de 3 segundos.",
    "BACKGROUND": "FONDO",
    "A picture behind the weapon (a map screenshot, a wallpaper...). Put your pictures in the backgrounds folder or choose one.":
        "Una imagen detrás del arma (captura de un mapa, un wallpaper...). Pon tus imágenes en la carpeta backgrounds o elige una.",
    "None (transparent or the look's sky)": "Ninguno (transparente o el cielo del look)",
    "Choose a picture...": "Elegir una imagen...", "Background picture": "Imagen de fondo",
    "Fine-tune camera and fingers": "Ajustar cámara y dedos",
    "Closer / farther": "Acercar / alejar", "Left / right": "Izquierda / derecha", "Up / down": "Arriba / abajo",
    "Tilt": "Inclinar", "Turn": "Girar", "Roll": "Rotar", "Zoom %": "Zoom %",
    "Left fingers": "Dedos izquierdos", "Right fingers": "Dedos derechos", "Reset": "Restablecer",
    "cm toward the weapon (+) or back (-)": "cm hacia el arma (+) o hacia atrás (-)",
    "cm to the right (+) or left (-)": "cm a la derecha (+) o a la izquierda (-)",
    "cm up (+) or down (-)": "cm arriba (+) o abajo (-)", "degrees up (+) or down (-)": "grados arriba (+) o abajo (-)",
    "degrees to the right (+) or left (-)": "grados a la derecha (+) o a la izquierda (-)",
    "degrees, tilts the picture": "grados, inclina la imagen", "lens zoom, 100 = as built": "zoom del lente, 100 = como se armó",
    "close (+) or open (-) the left hand, degrees per joint": "cierra (+) o abre (-) la mano izquierda, grados por articulación",
    "close (+) or open (-) the right hand, degrees per joint": "cierra (+) o abre (-) la mano derecha, grados por articulación",
    "Render series": "Render en serie",
    "Several weapons and camos at once: one picture of each, same pose and camera":
        "Varias armas y camos a la vez: una imagen de cada una, misma pose y cámara",
    "Tick the weapons and camos. Each weapon gets a picture with each camo, with the pose, camera and light you picked.":
        "Marca las armas y camos. Cada arma sale con cada camo, con la pose, cámara y luz que elegiste.",
    "WEAPONS": "ARMAS", "Videos instead of pictures": "Videos en vez de imágenes", "Render": "Renderizar",
    "Tick at least one weapon and one camo.": "Marca al menos un arma y una camo.",
    "Compare camos": "Comparar camos", "Tick at least two camos.": "Marca al menos dos camos.",
    "Pick several camos: a video that shows this weapon with each one, with its name":
        "Elige varias camos: un video que muestra esta arma con cada una, con su nombre",
    "Tick the camos in the order you want them. The video shows the weapon with each one for a moment, fading to the next, with the camo's name.":
        "Marca las camos en el orden que quieras. El video muestra el arma con cada una un momento y pasa a la siguiente con un fundido, con el nombre de la camo.",
    "Seconds per camo": "Segundos por camo",
    "Sunset": "Atardecer", "Night": "Noche", "Interior (photo studio)": "Interior (estudio de foto)",
    "Dark studio (soft backdrop)": "Estudio oscuro (fondo suave)",
    "STANCE": "POSTURA", "Standing": "De pie", "Wide stance": "Piernas abiertas", "Walking": "Caminando",
    "Crouching": "Agachado", "Kneeling": "Hincado",
    "How the operator stands: the arms and weapon keep the pose you pick below":
        "Cómo está parado el operador: brazos y arma mantienen la pose que elijas abajo",
    "None of those weapons has exported animations yet.": "Ninguna de esas armas tiene animaciones exportadas todavía.",
    "Share": "Compartir", "Post the last render to your Discord channel": "Publica el último render en tu canal de Discord",
    "Share to Discord": "Compartir en Discord", "Change Discord channel...": "Cambiar canal de Discord...",
    "Paste your channel's webhook link.\nIn Discord: channel settings > Integrations > Webhooks > New Webhook > Copy Webhook URL.":
        "Pega el link del webhook de tu canal.\nEn Discord: ajustes del canal > Integraciones > Webhooks > Nuevo webhook > Copiar URL del webhook.",
    "That is not a Discord webhook link.": "Eso no es un link de webhook de Discord.",
    "Sending to Discord...": "Enviando a Discord...", "Posted to Discord": "Publicado en Discord",
    "3D view": "Vista 3D", "See the weapon spinning, with its camo (rendered once, then instant)":
        "Mira el arma girando, con su camo (se renderiza una vez y luego es instantáneo)",
    "Rendering the 3D view...": "Renderizando la vista 3D...", "Could not render the 3D view": "No se pudo renderizar la vista 3D",
    "Drag to turn it. It spins by itself when you let go.": "Arrastra para girarla. Gira sola cuando la sueltas.",
    "One Blender renders them all in the background. You can keep using your PC.":
        "Un solo Blender las renderiza todas en segundo plano. Puedes seguir usando tu PC.",
}

# texts with numbers or names inside: (English regex, Spanish replacement)
ES_PATTERNS = [
    (r"Rendering the picture", "Renderizando la imagen"), (r"Rendering the video", "Renderizando el video"),
    (r"^v(.+) · free and open source$", r"v\1 · gratis y de código abierto"),
    (r"^Added (.+) to the queue\.$", r"Se agregó \1 a la cola."),
    (r"^Update to v(.+)$", r"Actualizar a v\1"), (r"^Downloading v(.+)$", r"Descargando v\1"),
    (r"^Update failed: (.*)$", r"Falló la actualización: \1"),
    (r"^Loading game files (\d+)/(\d+)$", r"Cargando archivos del juego \1/\2"),
    (r"^Start the queue \((\d+)\)$", r"Empezar la cola (\1)"),
    (r"^Queue · (\d+) of (\d+)$", r"Cola · \1 de \2"), (r"^Queue · (.+)$", r"Cola · \1"),
    (r"^Scene ready in Blender: (\d+) bones posed(.*)$",
     lambda m: f"Escena lista en Blender: {m.group(1)} huesos posados" + t(m.group(2))),
    (r", left hand moved (.+) cm off the handguard", r", mano izquierda movida \1 cm fuera del guardamanos"),
    (r"^Could not render the weapon picture: (.*)$", r"No se pudo renderizar la foto del arma: \1"),
    (r"^Could not render the skin picture: (.*)$", r"No se pudo renderizar la foto de la skin: \1"),
    (r"^Could not open it: (.*)$", r"No se pudo abrir: \1"), (r"^Could not open Saluki: (.*)$", r"No se pudo abrir Saluki: \1"),
    (r"^Failed: (.*)$", r"Falló: \1"), (r"^Done: (.*)$", r"Listo: \1"),
    (r"^Saluki · got (.+?)(, (\d+) sent to Blender)?$", lambda m: "Saluki · llegó " + m.group(1)
     + (f", {m.group(3)} enviado(s) a Blender" if m.group(3) else "")),
    (r"^Saluki · Merged (\d+) (.+) parts$", r"Saluki · se unieron \1 piezas de \2"),
    (r"^(\d+) animations?$", r"\1 animaciones"),
    (r"^Merged (\d+) parts into (.+)$", r"Se unieron \1 piezas en \2"),
    (r"^Warning: (.+) had no (.+) to attach to, left at the origin$", r"Aviso: \1 no tenía \2 donde pegarse, quedó en el origen"),
    (r"^Loaded the (.+) files\. If Saluki was already open, press Load Game in it again\.$",
     r"Se cargaron los archivos de \1. Si Saluki ya estaba abierto, vuelve a darle Load Game."),
    (r"^The launcher can't reach Cordycep\. In your Cordycep window type: (.+)$",
     r"El launcher no puede comunicarse con Cordycep. En tu ventana de Cordycep escribe: \1"),
    (r"^New file: (.+)$", r"Archivo nuevo: \1"), (r"^Blender imported (.+)$", r"Blender importó \1"),
    (r"^Opening Blender with (.+)$", r"Abriendo Blender con \1"),
    (r"^(\d+) versions found$", r"\1 versiones encontradas"), (r"^Dump failed: (.*)$", r"Falló el dump: \1"),
    (r"^Frame (\d+) done$", r"Cuadro \1 listo"),
    (r"^Copied: (.+)$", r"Copiado: \1"),
    (r"^In Saluki paste it in the search box, select all and press Export Selected\. The poses show up here by themselves\.$",
     "En Saluki pégalo en la búsqueda, selecciona todo y dale Export Selected. Las poses aparecen aquí solas."),
    (r"^No animations for this weapon yet\. In Saluki search (.+), select all and press Export Selected\.$",
     r"Aún no hay animaciones de esta arma. En Saluki busca \1, selecciona todo y dale Export Selected."),
    (r"^In Saluki: press Load Game if it was already open, paste \(Ctrl\+V\) in the search box:$",
     "En Saluki: dale Load Game si ya estaba abierto y pega (Ctrl+V) en la búsqueda:"),
    (r"^In Saluki: press Load Game, paste \(Ctrl\+V\) in the search box:$", "En Saluki: dale Load Game y pega (Ctrl+V) en la búsqueda:"),
    (r"^Then export these (\d+) models:$", r"Luego exporta estos \1 modelos:"),
    (r"^Parts are in (.+)$", r"Las piezas están en \1"),
    (r"^(\d+) versions of (.+) are ready in Exports$", r"\1 versiones de \2 están listas en Exportados"),
    (r"^If one of the _(v\d+) models is not in the list, export its _v0 instead\.$",
     r"Si alguno de los modelos _\1 no sale en la lista, exporta su _v0."),
    (r"^(\d+) of (\d+) maps$", r"\1 de \2 mapas"), (r"^Map ready: (.+)$", r"Mapa listo: \1"),
    (r"^Downloading GrayWolf (.+)\.\.\.$", r"Descargando GrayWolf \1..."), (r"^Exporting (.+)$", r"Exportando \1"),
    (r"^Opening Blender with (.+)$", r"Abriendo Blender con \1"),
    (r"^Could not export it: (.*)$", r"No se pudo exportar: \1"),
    (r"^(.+)  ·  ([\d.]+) (GB|MB) of game files$", r"\1  ·  \2 \3 de archivos del juego"),
    (r"^(.+) Warzone and DMZ maps are huge: use 1K textures\.$", lambda m: t(m.group(1)) + " Los mapas de Warzone y DMZ son enormes: usa texturas 1K."),
    (r"^Operator  ·  (.+)$", r"Operador  ·  \1"), (r"^Skin (\d+)$", r"Skin \1"),
    (r"^Unlocked with the (.+)$", r"Se desbloquea con \1"),
    (r"^(.+) · linked$", r"\1 · enlazado"),
    (r"^(\d+)   Game folder$", r"\1   Carpeta del juego"),
    (r"^(.+)\nToo old$", r"\1\nMuy viejo"),
    (r"^(.+) detected\.$", lambda m: m.group(1).replace("Multiplayer", "Multijugador").replace("Campaign", "Campaña")
     .replace(" and ", " y ") + " detectados."),
    (r"^Rendering a series of (\d+)$", r"Renderizando una serie de \1"),
    (r"^Rendering (\d+) of (\d+): (.+)$", r"Renderizando \1 de \2: \3"), (r"^Skipped (.+)$", r"Se saltó \1"),
    (r"^(\d+) of (\d+) done$", r"\1 de \2 listos"), (r"^Discord: (.*)$", r"Discord: \1"),
    (r"^Rendering the 3D view\.\.\. (\d+)/(\d+)$", r"Renderizando la vista 3D... \1/\2"), (r"^Preset: (.+)$", r"Preset: \1"),
    (r"^(\d+) of (\d+)$", r"\1 de \2"), (r"^Queue · (\d+) of (\d+)$", r"Cola · \1 de \2"),
    (r"^(\d+) of (\d+)  ·  (.*)$", lambda m: f"{m.group(1)} de {m.group(2)}  ·  " + t(m.group(3))),
    (r"^(\d+) of (\d+) (weapons|camos|skins|operators|exports)$",
     lambda m: f"{m.group(1)} de {m.group(2)} " + {"weapons": "armas", "camos": "camos", "skins": "skins",
                                                  "operators": "operadores", "exports": "exportados"}[m.group(3)]),
]

_lang = "en"
_table, _patterns = {}, []


def system_language():
    try:
        code = (locale.getlocale()[0] or "") or (locale.getdefaultlocale()[0] or "")
    except (ValueError, TypeError):
        code = ""
    return "es" if code.lower().startswith(("es", "spanish")) else "en"


def current():
    return _lang


def set_language(lang):
    global _lang, _table, _patterns
    _lang = lang if lang in dict(LANGUAGES) else "en"
    if _lang == "es":
        _table = ES
        _patterns = [(re.compile(p), r) for p, r in ES_PATTERNS]
    else:
        _table, _patterns = {}, []


def t(text):
    """The text in the current language (the English text when there is no translation)."""
    if not _table or not isinstance(text, str) or not text.strip():
        return text
    if text in _table:
        return _table[text]
    core = text.strip()
    if core != text and core in _table:
        lead = text[:len(text) - len(text.lstrip())]
        return lead + _table[core] + text[len(text.rstrip()):]
    if "\n" in text:
        return "\n".join(t(line) for line in text.split("\n"))
    for rx, rep in _patterns:
        if rx.search(core):
            out = rx.sub(rep, core)
            lead = text[:len(text) - len(text.lstrip())]
            return lead + out + text[len(text.rstrip()):]
    return text


_installed = False


def install(app):
    """Hooks Qt's text setters so every visible text goes through t(), and translates widgets
    built with text in their constructor the first time they are polished."""
    global _installed
    if _installed or _lang == "en":
        return
    _installed = True
    from PySide6.QtCore import QObject, QEvent
    from PySide6.QtWidgets import (QLabel, QAbstractButton, QWidget, QComboBox, QLineEdit, QPlainTextEdit,
                                   QGroupBox)

    def wrap(cls, name, index=0):
        orig = getattr(cls, name)

        def hooked(self, *args, **kw):
            if len(args) > index and isinstance(args[index], str):
                args = args[:index] + (t(args[index]),) + args[index + 1:]
            return orig(self, *args, **kw)
        setattr(cls, name, hooked)

    orig_add = QComboBox.addItem

    def add_item(self, *args, **kw):              # addItem(text, data) or addItem(icon, text, data)
        if args and isinstance(args[0], str):
            args = (t(args[0]),) + args[1:]
        elif len(args) > 1 and isinstance(args[1], str):
            args = (args[0], t(args[1])) + args[2:]
        return orig_add(self, *args, **kw)
    QComboBox.addItem = add_item

    for cls, name, index in ((QLabel, "setText", 0), (QAbstractButton, "setText", 0), (QWidget, "setToolTip", 0),
                             (QWidget, "setWindowTitle", 0), (QComboBox, "insertItem", 1),
                             (QComboBox, "setItemText", 1), (QLineEdit, "setPlaceholderText", 0),
                             (QPlainTextEdit, "setPlaceholderText", 0), (QPlainTextEdit, "appendPlainText", 0),
                             (QPlainTextEdit, "setPlainText", 0), (QGroupBox, "setTitle", 0)):
        wrap(cls, name, index)

    class Polisher(QObject):
        def eventFilter(self, obj, ev):
            if ev.type() == QEvent.Polish and not obj.property("fae_tr"):
                obj.setProperty("fae_tr", True)
                if isinstance(obj, (QLabel, QAbstractButton)) and callable(obj.text) and obj.text():
                    new = t(obj.text())
                    if new != obj.text():
                        obj.setText(new)
                if isinstance(obj, QWidget) and obj.toolTip():
                    obj.setToolTip(obj.toolTip())
                if isinstance(obj, QLineEdit) and obj.placeholderText():
                    obj.setPlaceholderText(obj.placeholderText())
            return False

    app._fae_polisher = Polisher(app)
    app.installEventFilter(app._fae_polisher)
