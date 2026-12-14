/*
 * Catálogo de especies de Mar de Vida Panamá.
 *
 * PARA AGREGAR UN ANIMAL NUEVO, copie el bloque del cangrejo y cambie:
 *   - id:        nombre corto sin espacios ni tildes (se usa en la dirección: #/especie/<id>)
 *   - foto:      imagen de la tarjeta de la galería (sitio/img/especies/)
 *   - modelos:   archivos .glb (sitio/modelos/<id>/). "organos" es opcional.
 *   - animaciones: nombres EXACTOS de las acciones de Blender (reposo = la que se repite siempre,
 *                  accion = la que se activa con el botón)
 *   - sonido:    archivo de audio (sitio/sonidos/<id>/). Si aún no existe, el botón aparece desactivado.
 *   - animaciones.enSitio: objeto o hueso que no debe desplazarse (para animaciones que viajan, como el salto)
 *   - animaciones.velocidadReposo: velocidad de la animación de reposo (1 = normal)
 *   - anatomia.apertura: si el modelo se abre con formas (morph targets) en lugar de apartar una tapa
 *   - anatomia:  lista de órganos. "nodos" son los nombres de los objetos en Blender
 *                (ojo: la web quita los puntos, así "Branquias.L" se escribe "BranquiasL").
 *
 * Los textos son de divulgación general; revísenlos con las fuentes que use la asignatura.
 */
export const ESPECIES = [
  {
    id: 'cangrejo',
    nombre: 'Cangrejo',
    cientifico: 'Infraorden Brachyura',
    lema: 'Armadura, pinzas y diez patas',
    habitat: 'Playas, manglares y costas rocosas',
    foto: 'img/especies/cangrejo.webp',
    modelos: {
      normal: 'modelos/cangrejo/cangrejo.glb',
      organos: 'modelos/cangrejo/cangrejo-organos.glb',
    },
    animaciones: {
      reposo: 'Idle_Cangrejo',
      accion: 'Baile_CrabRave',
      accionNombre: 'Bailar',
    },
    sonido: 'sonidos/cangrejo/cangrejo.mp3',
    descripcion:
      'Los cangrejos son crustáceos decápodos: tienen diez patas, y el primer par se transformó en pinzas ' +
      'que usan para alimentarse, defenderse y comunicarse. En las costas de Panamá, tanto en el Caribe como ' +
      'en el Pacífico, viven decenas de especies, desde cangrejos de manglar hasta cangrejos de tierra que ' +
      'bajan en masa al mar para soltar sus huevos.',
    datos: [
      ['Grupo', 'Crustáceos decápodos'],
      ['Esqueleto', 'Exoesqueleto de quitina y carbonato de calcio'],
      ['Respiración', 'Branquias, protegidas bajo el caparazón'],
      ['Alimentación', 'Omnívoro: algas, hojas, carroña y pequeños animales'],
      ['Dónde verlo en Panamá', 'Manglares, playas e islas de ambas costas'],
    ],
    curiosidad:
      'Para crecer, el cangrejo tiene que mudar: se sale de su caparazón viejo y, durante unas horas, ' +
      'queda blando hasta que el nuevo se endurece.',
    anatomia: {
      caparazon: 'caparazon', // id del órgano (de la lista de abajo) que se levanta para ver el interior
      cuerpo: ['Cangrejo_Diseccionado', 'Piso_Cavidad'],
      vista: [0.2, 1.5, 0.95], // dirección de la cámara en anatomía: desde arriba y de frente
      organos: [
        {
          id: 'corazon',
          nombre: 'Corazón',
          sistema: 'Circulatorio',
          color: '#e0827a',
          nodos: ['Corazon'],
          texto:
            'Está en la parte de arriba del cuerpo, justo debajo del caparazón. Bombea la hemolinfa (la «sangre» ' +
            'del cangrejo) por las arterias; la hemolinfa vuelve al corazón por unos orificios llamados ostiolos. ' +
            'Su sistema circulatorio es abierto y la hemolinfa lleva cobre, por eso se ve azulada.',
        },
        {
          id: 'branquias',
          nombre: 'Branquias',
          sistema: 'Respiratorio',
          color: '#a59a83',
          nodos: ['BranquiasL', 'BranquiasR'],
          texto:
            'Son láminas finas y plumosas, guardadas en dos cámaras a los lados del cuerpo. Toman el oxígeno del ' +
            'agua y también ayudan a regular las sales. Los cangrejos de tierra las mantienen húmedas para poder ' +
            'respirar fuera del mar.',
        },
        {
          id: 'estomago',
          nombre: 'Estómago',
          sistema: 'Digestivo',
          color: '#d9b4ab',
          nodos: ['Estomago'],
          texto:
            'Tiene dos cámaras. En la primera hay un «molinillo gástrico»: unos dientes duros que trituran la comida, ' +
            'porque el cangrejo no mastica con la boca. En la segunda se filtran las partículas más finas.',
        },
        {
          id: 'hepatopancreas',
          nombre: 'Hepatopáncreas',
          sistema: 'Digestivo',
          color: '#7d6a1d',
          nodos: ['Hepatopancreas'],
          texto:
            'Es el órgano más grande del interior. Hace a la vez el trabajo del hígado y del páncreas: produce ' +
            'enzimas digestivas, absorbe los nutrientes y guarda reservas de energía.',
        },
        {
          id: 'intestino',
          nombre: 'Intestino',
          sistema: 'Digestivo',
          color: '#cfb67e',
          nodos: ['Intestino'],
          texto:
            'Es un tubo que va desde el estómago hasta el final del abdomen, que el cangrejo lleva doblado debajo ' +
            'del cuerpo. Allí se absorbe agua y se forman los desechos.',
        },
        {
          id: 'gonadas',
          nombre: 'Gónadas',
          sistema: 'Reproductor',
          color: '#e0480a',
          nodos: ['Gonadas'],
          texto:
            'Producen los óvulos (en las hembras, de color naranja intenso) o los espermatozoides. La hembra lleva ' +
            'luego los huevos pegados bajo el abdomen hasta que nacen las larvas, que viven un tiempo en el plancton.',
        },
        {
          id: 'cerebro',
          nombre: 'Ganglio cerebroideo',
          sistema: 'Nervioso',
          color: '#efe9d3',
          nodos: ['Ganglio_Cerebroideo'],
          texto:
            'Es el «cerebro» del cangrejo, situado cerca de los ojos. Recibe la información de los ojos y de las ' +
            'antenas, con las que detecta olores y movimientos en el agua.',
        },
        {
          id: 'ganglio-toracico',
          nombre: 'Ganglio torácico',
          sistema: 'Nervioso',
          color: '#efe9d3',
          nodos: ['Ganglio_Toracico_Abdominal', 'Nervios'],
          texto:
            'Una masa de nervios fusionados en la parte de abajo del cuerpo, de la que salen los nervios hacia ' +
            'cada pata y cada pinza. Coordina el famoso caminar de lado.',
        },
        {
          id: 'caparazon',
          nombre: 'Caparazón',
          sistema: 'Exoesqueleto',
          color: '#c4452c',
          nodos: ['Caparazon_Dorsal'],
          texto:
            'La parte de arriba del exoesqueleto. Es duro, protege los órganos y sirve de anclaje a los músculos. ' +
            'Como no crece, el cangrejo lo cambia varias veces a lo largo de su vida (muda).',
        },
      ],
    },
    creditos:
      'Modelo base: «Crab 3d Model Free» de iRahulRajput (Sketchfab), licencia CC BY 4.0. ' +
      'Esqueleto, animaciones y órganos agregados por el equipo de Mar de Vida Panamá en Blender.',
  },
  {
    id: 'delfin',
    nombre: 'Delfín nariz de botella',
    cientifico: 'Tursiops truncatus',
    lema: 'Inteligencia y ecolocalización',
    habitat: 'Costas y mar abierto',
    foto: 'img/especies/delfin.webp',
    modelos: {
      normal: 'modelos/delfin/delfin.glb',
      organos: 'modelos/delfin/delfin-organos.glb',
    },
    animaciones: {
      reposo: 'Nado',
      accion: 'Nado_y_salto',
      accionNombre: 'Saltar',
      enSitio: 'Esqueleto_delfin', // en Blender el salto recorre ~25 m: en la web se hace sin salir de la pantalla
    },
    sonido: 'sonidos/delfin/delfin.mp3',
    descripcion:
      'Es un mamífero marino muy sociable que vive en grupos y se comunica con silbidos y chasquidos. ' +
      'Respira aire por el espiráculo, en lo alto de la cabeza, y «ve» con sonido: emite chasquidos y ' +
      'escucha el eco que rebota en sus presas. En Panamá se observa en Bocas del Toro y en las costas del Pacífico.',
    datos: [
      ['Grupo', 'Mamífero, cetáceo con dientes'],
      ['Tamaño', 'De 2 a 4 m de largo'],
      ['Peso', 'Entre 150 y 650 kg'],
      ['Alimentación', 'Peces y calamares, que traga enteros'],
      ['Dónde verlo en Panamá', 'Bocas del Toro y costas del Pacífico'],
    ],
    curiosidad:
      'Duerme con medio cerebro: un hemisferio descansa mientras el otro se mantiene alerta para subir a respirar.',
    anatomia: {
      caparazon: 'piel', // la mitad izquierda de la piel se aparta para ver el interior
      separacion: 'radial',
      cuerpo: ['Piel_y_grasa_derecha', 'Aleta_dorsal_derecha', 'Aleta_caudal_derecha', 'Aleta_pectoral_derecha'],
      nota: 'Se muestra una hembra. De los órganos pares solo aparece el derecho. Formas y posiciones simplificadas.',
      organos: [
        { id: 'piel', nombre: 'Piel y grasa', sistema: 'Piel', color: '#8fa3b5',
          nodos: ['Piel_y_grasa_izquierda', 'Aleta_dorsal_izquierda', 'Aleta_caudal_izquierda', 'Aleta_pectoral_izquierda', 'Ojo_exterior_izquierdo'],
          texto: 'Piel lisa que se renueva muy rápido y reduce el roce con el agua. Debajo hay una capa gruesa de grasa que aísla del frío, guarda energía y ayuda a flotar.' },
        { id: 'cerebro', nombre: 'Cerebro', sistema: 'Nervioso y sentidos', color: '#d79394', nodos: ['Cerebro'],
          texto: 'Encéfalo grande y muy plegado. Un hemisferio descansa mientras el otro sigue alerta para respirar.' },
        { id: 'cerebelo', nombre: 'Cerebelo', sistema: 'Nervioso y sentidos', color: '#b87179', nodos: ['Cerebelo'],
          texto: 'Coordina el equilibrio y el movimiento preciso en 3D.' },
        { id: 'medula-espinal', nombre: 'Médula espinal', sistema: 'Nervioso y sentidos', color: '#e7c754', nodos: ['Medula_espinal'],
          texto: 'Lleva las señales entre el encéfalo y el cuerpo.' },
        { id: 'nervio-optico', nombre: 'Nervio óptico', sistema: 'Nervioso y sentidos', color: '#e7c754', nodos: ['Nervio_optico'],
          texto: 'Envía la información de los ojos al cerebro.' },
        { id: 'ojo', nombre: 'Ojo', sistema: 'Nervioso y sentidos', color: '#e2e0d6', nodos: ['Ojo'],
          texto: 'Ve dentro y fuera del agua; cada ojo puede moverse por separado.' },
        { id: 'oido-interno-bula-timpanica', nombre: 'Oído interno (bula timpánica)', sistema: 'Nervioso y sentidos', color: '#dccfae', nodos: ['Oido_interno_bula_timpanica'],
          texto: 'Hueso del oído aislado del cráneo: permite localizar sonidos bajo el agua.' },
        { id: 'melon', nombre: 'Melón', sistema: 'Ecolocalización', color: '#efb641', nodos: ['Melon'],
          texto: 'Lente de grasa que enfoca los chasquidos de la ecolocalización.' },
        { id: 'labios-fonicos', nombre: 'Labios fónicos', sistema: 'Ecolocalización', color: '#e05ca0', nodos: ['Labios_fonicos'],
          texto: 'Vibran al pasar aire y producen chasquidos y silbidos.' },
        { id: 'grasa-mandibular', nombre: 'Grasa mandibular', sistema: 'Ecolocalización', color: '#e7cb6b', nodos: ['Grasa_mandibular'],
          texto: 'Recibe los ecos y los conduce hasta el oído.' },
        { id: 'espiraculo-y-vias-nasales', nombre: 'Espiráculo y vías nasales', sistema: 'Respiratorio', color: '#62a8cc', nodos: ['Espiraculo_y_vias_nasales'],
          texto: 'Respira por lo alto de la cabeza; un tapón muscular lo cierra al bucear.' },
        { id: 'sacos-aereos', nombre: 'Sacos aéreos', sistema: 'Respiratorio', color: '#96d6e8', nodos: ['Sacos_aereos'],
          texto: 'Reciclan aire para seguir emitiendo sonidos sin exhalar.' },
        { id: 'laringe', nombre: 'Laringe', sistema: 'Respiratorio', color: '#a4c3ce', nodos: ['Laringe'],
          texto: 'Forma de «pico de ganso»: separa la vía del aire de la del alimento.' },
        { id: 'traquea', nombre: 'Tráquea', sistema: 'Respiratorio', color: '#a4c3ce', nodos: ['Traquea'],
          texto: 'Corta, ancha y anillada: permite renovar el aire muy rápido.' },
        { id: 'bronquios', nombre: 'Bronquios', sistema: 'Respiratorio', color: '#a4c3ce', nodos: ['Bronquios'],
          texto: 'Distribuyen el aire hacia cada pulmón.' },
        { id: 'pulmon-derecho', nombre: 'Pulmón derecho', sistema: 'Respiratorio', color: '#db717d', nodos: ['Pulmon_derecho'],
          texto: 'Intercambia gases: renueva gran parte del aire en cada respiración.' },
        { id: 'diafragma', nombre: 'Diafragma', sistema: 'Respiratorio', color: '#b75d54', nodos: ['Diafragma'],
          texto: 'Músculo oblicuo y fuerte que impulsa la respiración.' },
        { id: 'corazon', nombre: 'Corazón', sistema: 'Circulatorio', color: '#991723', nodos: ['Corazon'],
          texto: 'Cuatro cavidades. Baja su ritmo al bucear para ahorrar oxígeno.' },
        { id: 'arterias', nombre: 'Arterias', sistema: 'Circulatorio', color: '#d61c1c', nodos: ['Arterias'],
          texto: 'Llevan sangre rica en oxígeno desde el corazón.' },
        { id: 'venas', nombre: 'Venas', sistema: 'Circulatorio', color: '#2646b8', nodos: ['Venas'],
          texto: 'Devuelven la sangre al corazón.' },
        { id: 'red-admirable', nombre: 'Red admirable', sistema: 'Circulatorio', color: '#2646b8', nodos: ['Red_admirable'],
          texto: 'Maraña de vasos que protege al cerebro de los cambios de presión y almacena sangre.' },
        { id: 'higado', nombre: 'Hígado', sistema: 'Digestivo', color: '#77352c', nodos: ['Higado'],
          texto: 'Procesa nutrientes y toxinas. Los delfines no tienen vesícula biliar.' },
        { id: 'esofago', nombre: 'Esófago', sistema: 'Digestivo', color: '#e09f6f', nodos: ['Esofago'],
          texto: 'Lleva los peces enteros desde la boca hasta el estómago.' },
        { id: 'estomago-anterior', nombre: 'Estómago anterior', sistema: 'Digestivo', color: '#e09f6f', nodos: ['Estomago_anterior'],
          texto: 'Cámara 1: almacena y tritura el alimento.' },
        { id: 'estomago-principal', nombre: 'Estómago principal', sistema: 'Digestivo', color: '#ca6558', nodos: ['Estomago_principal'],
          texto: 'Cámara 2: segrega ácido y enzimas.' },
        { id: 'estomago-pilorico', nombre: 'Estómago pilórico', sistema: 'Digestivo', color: '#e29296', nodos: ['Estomago_pilorico'],
          texto: 'Cámara 3: regula el paso al intestino (incluye la ampolla duodenal).' },
        { id: 'intestino', nombre: 'Intestino', sistema: 'Digestivo', color: '#dc8d81', nodos: ['Intestino'],
          texto: 'Muy largo y sin ciego: absorbe nutrientes y agua.' },
        { id: 'pancreas', nombre: 'Páncreas', sistema: 'Digestivo', color: '#e2bf74', nodos: ['Pancreas'],
          texto: 'Aporta enzimas digestivas e insulina.' },
        { id: 'bazo', nombre: 'Bazo', sistema: 'Digestivo', color: '#612850', nodos: ['Bazo'],
          texto: 'Pequeño; filtra la sangre y participa en las defensas.' },
        { id: 'lengua', nombre: 'Lengua', sistema: 'Digestivo', color: '#c45f69', nodos: ['Lengua'],
          texto: 'Ayuda a tragar y a succionar.' },
        { id: 'rinon-derecho', nombre: 'Riñón derecho', sistema: 'Urinario', color: '#85362f', nodos: ['Rinon_derecho'],
          texto: 'Riñón reniculado (cientos de lóbulos): elimina el exceso de sal.' },
        { id: 'ureter', nombre: 'Uréter', sistema: 'Urinario', color: '#eee068', nodos: ['Ureter'],
          texto: 'Conduce la orina del riñón a la vejiga.' },
        { id: 'vejiga', nombre: 'Vejiga', sistema: 'Urinario', color: '#eee068', nodos: ['Vejiga'],
          texto: 'Almacena la orina.' },
        { id: 'ovario', nombre: 'Ovario', sistema: 'Reproductor (hembra)', color: '#c565a0', nodos: ['Ovario'],
          texto: 'Produce óvulos y hormonas.' },
        { id: 'utero', nombre: 'Útero', sistema: 'Reproductor (hembra)', color: '#c565a0', nodos: ['Utero'],
          texto: 'Aquí se desarrolla la cría durante unos 12 meses.' },
        { id: 'musculo-epaxial', nombre: 'Músculo epaxial', sistema: 'Muscular', color: '#862626', nodos: ['Musculo_epaxial'],
          texto: 'Sube la cola. Guarda mucha mioglobina: reserva de oxígeno para bucear.' },
        { id: 'musculo-hipaxial', nombre: 'Músculo hipaxial', sistema: 'Muscular', color: '#862626', nodos: ['Musculo_hipaxial'],
          texto: 'Baja la cola: genera el empuje junto con el epaxial.' },
        { id: 'vertebras-cervicales', nombre: 'Vértebras cervicales', sistema: 'Esqueleto', color: '#dccfae', nodos: ['Vertebras_cervicales'],
          texto: '7 vértebras muy cortas; dan una cabeza rígida e hidrodinámica.' },
        { id: 'vertebras-toracicas', nombre: 'Vértebras torácicas', sistema: 'Esqueleto', color: '#dccfae', nodos: ['Vertebras_toracicas'],
          texto: 'Sostienen las costillas y protegen la médula en el tórax.' },
        { id: 'vertebras-lumbares', nombre: 'Vértebras lumbares', sistema: 'Esqueleto', color: '#dccfae', nodos: ['Vertebras_lumbares'],
          texto: 'Zona larga donde se anclan los potentes músculos del nado.' },
        { id: 'vertebras-caudales', nombre: 'Vértebras caudales', sistema: 'Esqueleto', color: '#dccfae', nodos: ['Vertebras_caudales'],
          texto: 'Transmiten la fuerza muscular hasta la aleta caudal.' },
        { id: 'discos-intervertebrales', nombre: 'Discos intervertebrales', sistema: 'Esqueleto', color: '#dccfae', nodos: ['Discos_intervertebrales'],
          texto: 'Amortiguan y permiten la flexión vertical de la columna.' },
        { id: 'huesos-chevron', nombre: 'Huesos chevron', sistema: 'Esqueleto', color: '#dccfae', nodos: ['Huesos_chevron'],
          texto: 'Protegen los vasos de la cola y dan palanca a los músculos ventrales.' },
        { id: 'costillas', nombre: 'Costillas', sistema: 'Esqueleto', color: '#dccfae', nodos: ['Costillas'],
          texto: 'Caja torácica flexible que se comprime durante las inmersiones.' },
        { id: 'esternon', nombre: 'Esternón', sistema: 'Esqueleto', color: '#dccfae', nodos: ['Esternon'],
          texto: 'Une ventralmente las primeras costillas.' },
        { id: 'craneo', nombre: 'Cráneo', sistema: 'Esqueleto', color: '#dccfae', nodos: ['Craneo'],
          texto: 'Protege el encéfalo; el hocico (rostro) sostiene los dientes superiores.' },
        { id: 'mandibula', nombre: 'Mandíbula', sistema: 'Esqueleto', color: '#dccfae', nodos: ['Mandibula'],
          texto: 'Sostiene los dientes inferiores y conduce el sonido hacia el oído.' },
        { id: 'dientes', nombre: 'Dientes', sistema: 'Esqueleto', color: '#f5f0de', nodos: ['Dientes'],
          texto: 'Unos 88 dientes cónicos para sujetar presas; no mastica.' },
        { id: 'huesos-pelvicos-vestigiales', nombre: 'Huesos pélvicos vestigiales', sistema: 'Esqueleto', color: '#dccfae', nodos: ['Huesos_pelvicos_vestigiales'],
          texto: 'Restos de las patas traseras de sus antepasados terrestres.' },
        { id: 'huesos-aleta-pectoral', nombre: 'Huesos aleta pectoral', sistema: 'Esqueleto', color: '#dccfae', nodos: ['Huesos_aleta_pectoral'],
          texto: 'Mismos huesos que un brazo humano: húmero, radio, cúbito y dedos. Sirven para dirigir.' },
      ],
    },
    creditos: 'Modelo, esqueleto, animaciones y anatomía: equipo de Mar de Vida Panamá (Blender).',
  },
  {
    id: 'ballena',
    nombre: 'Ballena jorobada',
    cientifico: 'Megaptera novaeangliae',
    lema: 'Gigante viajera de los mares',
    habitat: 'Mar abierto y aguas costeras',
    foto: 'img/especies/ballena.webp',
    modelos: {
      normal: 'modelos/ballena/ballena.glb',
    },
    animaciones: {
      reposo: 'Take 001',
      velocidadReposo: 0.35, // en reposo nada despacio; el botón la hace nadar a velocidad normal
      accion: 'Take 001',
      accionNombre: 'Nadar',
    },
    sonido: 'sonidos/ballena/ballena.mp3',
    descripcion:
      'Cada año, ballenas jorobadas del hemisferio sur viajan miles de kilómetros hasta las aguas cálidas del ' +
      'Pacífico panameño para aparearse y dar a luz. Los machos son famosos por sus cantos largos y complejos, ' +
      'que pueden oírse a kilómetros de distancia bajo el agua.',
    datos: [
      ['Grupo', 'Mamífero, cetáceo con barbas'],
      ['Tamaño', 'De 12 a 16 m de largo'],
      ['Peso', 'De 25 a 40 toneladas'],
      ['Temporada en Panamá', 'Aproximadamente de julio a octubre'],
      ['Dónde verla', 'Archipiélago de las Perlas, Golfo de Chiriquí y Coiba'],
    ],
    curiosidad:
      'Sus aletas pectorales pueden medir casi un tercio de su cuerpo: son las más largas de todas las ballenas.',
    creditos: 'Modelo esculpido en Nomad Sculpt y animado en Blender por el equipo de Mar de Vida Panamá.',
  },
  {
    id: 'tortuga',
    nombre: 'Tortuga marina',
    cientifico: 'Superfamilia Chelonioidea',
    lema: 'Navegante milenaria',
    habitat: 'Arrecifes, praderas marinas y playas de anidación',
    foto: 'img/especies/tortuga.webp',
    modelos: {
      normal: 'modelos/tortuga/tortuga.glb',
    },
    animaciones: {
      reposo: 'Take 001',
      velocidadReposo: 0.4, // en reposo nada despacio; el botón la hace nadar a velocidad normal
      accion: 'Take 001',
      accionNombre: 'Nadar',
    },
    sonido: 'sonidos/tortuga/tortuga.mp3',
    descripcion:
      'Las tortugas marinas existen desde la época de los dinosaurios. Pasan casi toda su vida en el mar y ' +
      'las hembras vuelven a la misma playa donde nacieron para poner sus huevos. Panamá recibe cinco de las ' +
      'siete especies del mundo, como la tortuga verde, la carey y la baula.',
    datos: [
      ['Grupo', 'Reptil marino'],
      ['Tamaño', 'De 0,7 a 2 m, según la especie'],
      ['Alimentación', 'Pastos marinos, algas, medusas o esponjas, según la especie'],
      ['Esperanza de vida', 'Más de 50 años'],
      ['Dónde verla en Panamá', 'Isla Cañas, Bocas del Toro y Coiba'],
    ],
    curiosidad:
      'La temperatura de la arena decide si de un huevo nace macho o hembra: con más calor nacen más hembras.',
    creditos: 'Modelo esculpido en Nomad Sculpt, texturizado y animado en Blender por el equipo de Mar de Vida Panamá.',
  },
  {
    id: 'manati',
    nombre: 'Manatí antillano',
    cientifico: 'Trichechus manatus',
    lema: 'La vaca marina de Bocas del Toro',
    habitat: 'Ríos, lagunas costeras y manglares',
    foto: 'img/especies/manati.webp',
    modelos: {
      // un solo archivo: piel, órganos, esqueleto, nado y apertura
      normal: 'modelos/manati/manati.glb',
      organos: 'modelos/manati/manati.glb',
    },
    animaciones: {
      reposo: 'Nadar',
      velocidadReposo: 0.45,
      accion: 'Nadar',
      accionNombre: 'Nadar',
    },
    sonido: 'sonidos/manati/manati.m4a',
    descripcion:
      'El manatí es un mamífero herbívoro grande y tranquilo que pasa el día comiendo plantas acuáticas. ' +
      'Vive entre el agua dulce y el mar, y sale a respirar cada pocos minutos. En Panamá se encuentra sobre ' +
      'todo en Bocas del Toro y en el lago Gatún, y está en peligro por los choques con botes y la pérdida de su hábitat.',
    datos: [
      ['Grupo', 'Mamífero, sirenio'],
      ['Tamaño', 'De 2,5 a 4 m de largo'],
      ['Peso', 'De 200 a 600 kg'],
      ['Alimentación', 'Plantas acuáticas: hasta un 10 % de su peso al día'],
      ['Dónde verlo en Panamá', 'Bocas del Toro (San San Pond Sak) y lago Gatún'],
    ],
    curiosidad:
      'Sus dientes se renuevan toda la vida: los gastados se caen por delante y nuevos avanzan desde atrás, como en una cinta.',
    creditos: 'Modelo, órganos, esqueleto y animaciones creados en Blender por el equipo de Mar de Vida Panamá.',
    anatomia: {
      caparazon: 'piel',
      // el cuerpo se abre en dos mitades con las formas «Abrir_1…3» del modelo (como en el visor original)
      apertura: { malla: 'Manati_Piel', formas: ['Abrir_1', 'Abrir_2', 'Abrir_3'] },
      soltarEsqueleto: true, // los órganos están unidos al esqueleto: se sueltan para poder separarlos
      separacion: 'radial',
      direccion: [0, 0, 1],
      reparto: [1.3, 2.6, 0.8], // al separar, la piel se oculta y los órganos se abren sobre todo en vertical
      vista: [0.35, 0.3, 1],
      cuerpo: [],
      organos: [
        { id: 'piel', nombre: 'Piel', sistema: 'Piel', color: '#8d8a7e', nodos: ['Manati_Piel'],
          texto: 'Piel gruesa y rugosa (hasta 5 cm) que suele cubrirse de algas. Tiene pelos dispersos y vibrisas sensoriales en el hocico.' },
        { id: 'cerebro', nombre: 'Cerebro', sistema: 'Nervioso', color: '#e5bfb8', nodos: ['Cerebro'],
          texto: 'Pequeño y liso en relación con el tamaño del cuerpo. Procesa la enorme sensibilidad táctil de las vibrisas del hocico.' },
        { id: 'traquea', nombre: 'Tráquea y bronquios', sistema: 'Respiratorio', color: '#e7cebf', nodos: ['Traquea'],
          texto: 'Conducto corto reforzado por anillos de cartílago que lleva el aire desde las fosas nasales hasta los pulmones.' },
        { id: 'pulmon-izquierdo', nombre: 'Pulmón izquierdo', sistema: 'Respiratorio', color: '#d4868e', nodos: ['Pulmon_izquierdo'],
          texto: 'Muy largo y aplanado: recorre casi todo el dorso. Funciona como un chaleco de flotación; regulando el aire el manatí sube o baja.' },
        { id: 'pulmon-derecho', nombre: 'Pulmón derecho', sistema: 'Respiratorio', color: '#d4868e', nodos: ['Pulmon_derecho'],
          texto: 'Igual de alargado que el izquierdo. El manatí sale a respirar cada 3 a 5 minutos y en reposo aguanta hasta 20 minutos.' },
        { id: 'corazon', nombre: 'Corazón', sistema: 'Circulatorio', color: '#aa353c', nodos: ['Corazon'],
          texto: 'Grande y de cuatro cámaras, con la aorta (rojo) y el tronco pulmonar (azul). Late despacio, acorde a su metabolismo lento.' },
        { id: 'estomago', nombre: 'Estómago', sistema: 'Digestivo', color: '#daa290', nodos: ['Estomago'],
          texto: 'Estómago simple con una glándula accesoria que segrega jugos para digerir plantas acuáticas duras.' },
        { id: 'higado', nombre: 'Hígado', sistema: 'Digestivo', color: '#95423c', nodos: ['Higado'],
          texto: 'Órgano lobulado que procesa los nutrientes absorbidos y almacena energía.' },
        { id: 'intestino-delgado', nombre: 'Intestino delgado', sistema: 'Digestivo', color: '#e7aa9b', nodos: ['Intestino_delgado'],
          texto: 'Parte de un intestino que en total supera los 40 m de largo. Absorbe los nutrientes de las plantas.' },
        { id: 'intestino-grueso', nombre: 'Intestino grueso', sistema: 'Digestivo', color: '#bf8b6c', nodos: ['Intestino_grueso'],
          texto: 'Tiene bolsitas (haustras) donde las bacterias fermentan la celulosa de las plantas, como en los caballos.' },
        { id: 'rinon-izquierdo', nombre: 'Riñón izquierdo', sistema: 'Urinario', color: '#ad5950', nodos: ['Rinon_izquierdo'],
          texto: 'Riñón lobulado que filtra la sangre y regula la sal y el agua: el manatí vive en agua dulce y salada.' },
        { id: 'rinon-derecho', nombre: 'Riñón derecho', sistema: 'Urinario', color: '#ad5950', nodos: ['Rinon_derecho'],
          texto: 'Riñón lobulado que filtra la sangre y regula el equilibrio de sal y agua.' },
        { id: 'columna-vertebral', nombre: 'Columna vertebral', sistema: 'Esqueleto', color: '#e7dfcb', nodos: ['Columna_vertebral'],
          texto: 'Solo 6 vértebras en el cuello (casi todos los mamíferos tienen 7). Huesos densos y pesados que actúan como lastre.' },
      ],
    },
  },
];


/** Especies previstas que aún no tienen modelo: se muestran como «Próximamente». */
export const PROXIMAMENTE = [];
