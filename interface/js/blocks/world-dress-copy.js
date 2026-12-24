// @ts-check
// The words of the world's dress boards (wireframe canvas UB-22 to UB-31), verbatim: each board's kicker, title, credit line and note, each group's
// heading and note, and each picture's accessible name and caption, with the piece it shows (an id of office/art/decor/pieces.js), the scale it is shown
// at (art pixels to CSS pixels), the frame of a strip and the figure that wears a costume. Data only.

/**
 * @typedef {{piece: string, alt: string, cap: string, scale: number, frame?: number, look?: string}} DressCell
 * @typedef {{title: string, note: string, cells: DressCell[]}} DressGroup
 * @typedef {{id: string, state: string, name: string, kicker: string, title: string, credit: string, meta: string, groups: DressGroup[]}} DressBoard
 */

/** @type {readonly DressBoard[]} */
export const DRESS_BOARDS = Object.freeze([
  {
    id: "ub-22",
    state: "ub-22/christmas",
    name: "UB-22 · Holiday pieces · Christmas",
    kicker: "openhora interface · world art · holidays",
    title: "Holiday pieces: Christmas",
    credit: "Code ported from Habblaud and new procedural code in its style (MIT, copyright 2026 Márcio Junior), commit faa1a01", // validate: allow english-only -- the copyright holder's name
    meta: "The approved Christmas pieces. Every pixel comes from code, exported as a PNG file at 1 file pixel for each art pixel and shown here at 4 times with crisp pixels; no image from another source is used. Decor is an overlay and a costume item only: the pieces are drawn over the room and never move or replace a desk, a seat, a plant or a walk path. Under reduced motion every effect stands still, and the first frame of each strip is the still frame. Dark and light are one markup; the art is the same in both and only the ground behind it changes.",
    groups: [
      { title: "The room", note: "The rug, the wall garland with its soft lights, the wreath on the elevator door, and the window snow.", cells: [
        { piece: "christmas.rug", alt: "Christmas rug", cap: "Rug · 96 × 64 px", scale: 4 },
        { piece: "christmas.wall", alt: "Christmas wall", cap: "Wall · 96 × 32 px", scale: 4 },
        { piece: "christmas.wall-lights", alt: "Christmas wall lights", cap: "Wall lights (still frame) · 96 × 32 px", scale: 4, frame: 0 },
        { piece: "christmas.wreath", alt: "Wreath", cap: "Wreath · 24 × 29 px", scale: 4 },
        { piece: "christmas.elevator", alt: "Elevator door with the wreath", cap: "Elevator door · 34 × 49 px", scale: 4 },
        { piece: "christmas.window", alt: "Window with snow", cap: "Window snow (still frame) · 24 × 15 px", scale: 4, frame: 0 },
      ] },
      { title: "Props", note: "The tree and the gifts stand on free floor.", cells: [
        { piece: "christmas.tree", alt: "Christmas tree", cap: "Tree · 48 × 64 px", scale: 4 },
        { piece: "christmas.gifts", alt: "Three gifts", cap: "Gifts · 32 × 19 px", scale: 4 },
        { piece: "christmas.gift", alt: "One gift", cap: "Gift · 17 × 15 px", scale: 4 },
        { piece: "christmas.snow-pile", alt: "Snow pile", cap: "Snow pile (inside the office) · 28 × 14 px", scale: 4 },
        { piece: "christmas.plant", alt: "Plant covered with frost and snow", cap: "Plant with frost and snow · 27 × 40 px", scale: 4 },
      ] },
      { title: "On the figures", note: "Ada, Bruno and Clara in the santa costume.", cells: [
        { piece: "christmas.santa", alt: "Ada", cap: "Ada · santa costume · 24 × 34 px", scale: 4, look: "ada" },
        { piece: "christmas.santa", alt: "Bruno", cap: "Bruno · santa costume · 24 × 34 px", scale: 4, look: "bruno" },
        { piece: "christmas.santa", alt: "Clara", cap: "Clara · santa costume · 24 × 34 px", scale: 4, look: "clara" },
      ] },
      { title: "The sample room (2 times)", note: "The same room with no decor, and dressed for Christmas. Nothing moves: the desks, the seats, the plant and the paths stay where they are, and the props stand on free floor. The lights are the still frame.", cells: [
        { piece: "room.plain", alt: "Sample room with no decor", cap: "No decor · 192 × 160 px", scale: 2 },
        { piece: "room.christmas", alt: "Sample room dressed for Christmas", cap: "Christmas · 192 × 160 px", scale: 2 },
      ] },
    ],
  },
  {
    id: "ub-23",
    state: "ub-23/halloween",
    name: "UB-23 · Holiday pieces · Halloween",
    kicker: "openhora interface · world art · holidays",
    title: "Holiday pieces: Halloween",
    credit: "Code ported from Habblaud and new procedural code in its style (MIT, copyright 2026 Márcio Junior), commit faa1a01", // validate: allow english-only -- the copyright holder's name
    meta: "The approved Halloween pieces. Every pixel comes from code, exported as a PNG file at 1 file pixel for each art pixel and shown here at 4 times with crisp pixels; no image from another source is used. Decor is an overlay and a costume item only: the pieces are drawn over the room and never move or replace a desk, a seat, a plant or a walk path. Under reduced motion every effect stands still, and the first frame of each strip is the still frame. Dark and light are one markup; the art is the same in both and only the ground behind it changes.",
    groups: [
      { title: "The room", note: "The rug, the wall with its cobwebs, spider and lamps, the soft wall lights, and the elevator door with the bat.", cells: [
        { piece: "halloween.rug", alt: "Halloween rug", cap: "Rug · 96 × 64 px", scale: 4 },
        { piece: "halloween.wall", alt: "Halloween wall", cap: "Wall · 96 × 32 px", scale: 4 },
        { piece: "halloween.wall-lights", alt: "Halloween wall lights", cap: "Wall lights (still frame) · 96 × 32 px", scale: 4, frame: 0 },
        { piece: "halloween.elevator", alt: "Elevator door with the bat", cap: "Elevator door · 39 × 39 px", scale: 4 },
      ] },
      { title: "Props", note: "The pumpkin, the ghost and the bat, with each animated strip frame by frame.", cells: [
        { piece: "halloween.pumpkin", alt: "Jack-o-lantern", cap: "Pumpkin · 28 × 24 px", scale: 4 },
        { piece: "halloween.ghost", alt: "Ghost, frame 1", cap: "Ghost · frame 1 of 2 (still) · 28 × 38 px", scale: 4, frame: 0 },
        { piece: "halloween.ghost", alt: "Ghost, frame 2", cap: "Ghost · frame 2 of 2 · 28 × 38 px", scale: 4, frame: 1 },
        { piece: "halloween.bat", alt: "Bat, frame 1", cap: "Bat · frame 1 of 2 (still) · 39 × 23 px", scale: 4, frame: 0 },
        { piece: "halloween.bat", alt: "Bat, frame 2", cap: "Bat · frame 2 of 2 · 39 × 23 px", scale: 4, frame: 1 },
      ] },
      { title: "On the figures", note: "Ada, Bruno and Clara in the witch costume, the pumpkin hat and the vampire costume.", cells: [
        { piece: "halloween.witch", alt: "Ada", cap: "Ada · witch costume · 24 × 34 px", scale: 4, look: "ada" },
        { piece: "halloween.witch", alt: "Bruno", cap: "Bruno · witch costume · 24 × 34 px", scale: 4, look: "bruno" },
        { piece: "halloween.witch", alt: "Clara", cap: "Clara · witch costume · 24 × 34 px", scale: 4, look: "clara" },
        { piece: "halloween.pumpkin-hat", alt: "Ada", cap: "Ada · pumpkin hat · 24 × 34 px", scale: 4, look: "ada" },
        { piece: "halloween.pumpkin-hat", alt: "Bruno", cap: "Bruno · pumpkin hat · 24 × 34 px", scale: 4, look: "bruno" },
        { piece: "halloween.pumpkin-hat", alt: "Clara", cap: "Clara · pumpkin hat · 24 × 34 px", scale: 4, look: "clara" },
        { piece: "halloween.vampire", alt: "Ada", cap: "Ada · vampire · 24 × 34 px", scale: 4, look: "ada" },
        { piece: "halloween.vampire", alt: "Bruno", cap: "Bruno · vampire · 24 × 34 px", scale: 4, look: "bruno" },
        { piece: "halloween.vampire", alt: "Clara", cap: "Clara · vampire · 24 × 34 px", scale: 4, look: "clara" },
      ] },
      { title: "The sample room (2 times)", note: "The same room with no decor, and dressed for Halloween. Nothing moves: the desks, the seats, the plant and the paths stay where they are, and the props stand on free floor. The lights, the ghost and the bat are the still frame.", cells: [
        { piece: "room.plain", alt: "Sample room with no decor", cap: "No decor · 192 × 160 px", scale: 2 },
        { piece: "room.halloween", alt: "Sample room dressed for Halloween", cap: "Halloween · 192 × 160 px", scale: 2 },
      ] },
    ],
  },
  {
    id: "ub-24",
    state: "ub-24/carnival",
    name: "UB-24 · Holiday pieces · Carnival",
    kicker: "openhora interface · world art · holidays",
    title: "Holiday pieces: Carnival",
    credit: "New procedural code in the style of Habblaud's art (MIT, copyright 2026 Márcio Junior), commit faa1a01", // validate: allow english-only -- the copyright holder's name
    meta: "The approved Carnival pieces. Every pixel comes from code, exported as a PNG file at 1 file pixel for each art pixel and shown here at 4 times with crisp pixels; no image from another source is used. Decor is an overlay and a costume item only: the pieces are drawn over the room and never move or replace a desk, a seat, a plant or a walk path. Wall decor stays on the wall, and ceiling decor hangs over the floor, at least one tile from the wall, on a thin cord with a soft floor shadow. Under reduced motion every effect stands still, and the first frame of each strip is the still frame. Dark and light are one markup; the art is the same in both and only the ground behind it changes.",
    groups: [
      { title: "The room", note: "The rug, the streamers, the pennants and the ribbon strips on the wall, and the umbrellas hanging from the ceiling.", cells: [
        { piece: "carnival.rug", alt: "Carnival rug", cap: "Rug · 96 × 64 px", scale: 4 },
        { piece: "carnival.streamers", alt: "Streamers on the wall", cap: "Streamers on the wall · 96 × 32 px", scale: 4 },
        { piece: "carnival.pennants", alt: "Pennants on the wall", cap: "Pennants on the wall · 96 × 32 px", scale: 4 },
        { piece: "carnival.ribbons", alt: "Ribbon strips on the wall", cap: "Ribbon strips on the wall · 96 × 32 px", scale: 4 },
        { piece: "carnival.umbrellas", alt: "Umbrellas hanging from the ceiling", cap: "Umbrellas hanging from the ceiling · 48 × 59 px", scale: 4 },
      ] },
      { title: "Props", note: "Confetti on the floor and falling, frame by frame.", cells: [
        { piece: "carnival.floor-confetti", alt: "Floor confetti", cap: "Floor confetti (still) · 64 × 48 px", scale: 4 },
        { piece: "carnival.falling-confetti", alt: "Falling confetti", cap: "Falling confetti · frame 1 of 3 (still) · 48 × 40 px", scale: 4, frame: 0 },
        { piece: "carnival.falling-confetti", alt: "Falling confetti", cap: "Falling confetti · frame 2 of 3 · 48 × 40 px", scale: 4, frame: 1 },
        { piece: "carnival.falling-confetti", alt: "Falling confetti", cap: "Falling confetti · frame 3 of 3 · 48 × 40 px", scale: 4, frame: 2 },
      ] },
      { title: "On the figures", note: "Ada, Bruno and Clara with the eye mask and the bead necklace, and with the small frevo umbrella.", cells: [
        { piece: "carnival.mask", alt: "Ada", cap: "Ada · mask and necklace · 24 × 34 px", scale: 4, look: "ada" },
        { piece: "carnival.mask", alt: "Bruno", cap: "Bruno · mask and necklace · 24 × 34 px", scale: 4, look: "bruno" },
        { piece: "carnival.mask", alt: "Clara", cap: "Clara · mask and necklace · 24 × 34 px", scale: 4, look: "clara" },
        { piece: "carnival.frevo", alt: "Ada", cap: "Ada · frevo umbrella · 30 × 40 px", scale: 4, look: "ada" },
        { piece: "carnival.frevo", alt: "Bruno", cap: "Bruno · frevo umbrella · 30 × 40 px", scale: 4, look: "bruno" },
        { piece: "carnival.frevo", alt: "Clara", cap: "Clara · frevo umbrella · 30 × 40 px", scale: 4, look: "clara" },
      ] },
      { title: "The sample room (2 times)", note: "The same room with no decor, and dressed for Carnival. Nothing moves: the desks, the seats, the plant and the paths stay where they are, and the props stand on free floor. The confetti is the still frame.", cells: [
        { piece: "room.plain", alt: "Sample room with no decor", cap: "No decor · 192 × 160 px", scale: 2 },
        { piece: "room.carnival", alt: "Sample room dressed for Carnival", cap: "Carnival · 192 × 160 px", scale: 2 },
      ] },
    ],
  },
  {
    id: "ub-25",
    state: "ub-25/festa-junina",
    name: "UB-25 · Holiday pieces · Festa Junina",
    kicker: "openhora interface · world art · holidays",
    title: "Holiday pieces: Festa Junina",
    credit: "New procedural code in the style of Habblaud's art (MIT, copyright 2026 Márcio Junior), commit faa1a01", // validate: allow english-only -- the copyright holder's name
    meta: "The approved Festa Junina pieces. Every pixel comes from code, exported as a PNG file at 1 file pixel for each art pixel and shown here at 4 times with crisp pixels; no image from another source is used. Decor is an overlay and a costume item only: the pieces are drawn over the room and never move or replace a desk, a seat, a plant or a walk path. Wall decor stays on the wall, and ceiling decor hangs over the floor, at least one tile from the wall, on a thin cord with a soft floor shadow. Under reduced motion every effect stands still, and the first frame of each strip is the still frame. Dark and light are one markup; the art is the same in both and only the ground behind it changes.",
    groups: [
      { title: "The room", note: "The gingham rug, the paper flags on the wall, and the paper lanterns hanging from the ceiling.", cells: [
        { piece: "june.rug", alt: "Festa Junina rug", cap: "Rug · 96 × 64 px", scale: 4 },
        { piece: "june.flags", alt: "Paper flags on the wall", cap: "Paper flags on the wall · 96 × 32 px", scale: 4 },
        { piece: "june.lanterns", alt: "Paper lanterns hanging from the ceiling", cap: "Paper lanterns hanging from the ceiling · 47 × 60 px", scale: 4 },
      ] },
      { title: "Props", note: "The lanterns by themselves, and the bonfire frame by frame; the bonfire is decor only and blocks nothing; on the city's patio it glows at night.", cells: [
        { piece: "june.faceted", alt: "Faceted lantern", cap: "Faceted lantern · 19 × 36 px", scale: 4 },
        { piece: "june.faceted-lit", alt: "Faceted lantern, lit", cap: "Faceted lantern, lit · 23 × 38 px", scale: 4 },
        { piece: "june.accordion", alt: "Accordion lantern", cap: "Accordion lantern · 18 × 27 px", scale: 4 },
        { piece: "june.bonfire", alt: "Bonfire", cap: "Bonfire · frame 1 of 3 (still) · 26 × 24 px", scale: 4, frame: 0 },
        { piece: "june.bonfire", alt: "Bonfire", cap: "Bonfire · frame 2 of 3 · 26 × 24 px", scale: 4, frame: 1 },
        { piece: "june.bonfire", alt: "Bonfire", cap: "Bonfire · frame 3 of 3 · 26 × 24 px", scale: 4, frame: 2 },
      ] },
      { title: "On the figures", note: "Ada, Bruno and Clara in the straw hat with a frayed brim.", cells: [
        { piece: "june.straw-hat", alt: "Ada", cap: "Ada · straw hat · 24 × 34 px", scale: 4, look: "ada" },
        { piece: "june.straw-hat", alt: "Bruno", cap: "Bruno · straw hat · 24 × 34 px", scale: 4, look: "bruno" },
        { piece: "june.straw-hat", alt: "Clara", cap: "Clara · straw hat · 24 × 34 px", scale: 4, look: "clara" },
      ] },
      { title: "The sample room (2 times)", note: "The same room with no decor, and dressed for Festa Junina. Nothing moves: the desks, the seats, the plant and the paths stay where they are, and the props stand on free floor. The bonfire flame is the still frame.", cells: [
        { piece: "room.plain", alt: "Sample room with no decor", cap: "No decor · 192 × 160 px", scale: 2 },
        { piece: "room.june", alt: "Sample room dressed for Festa Junina", cap: "Festa Junina · 192 × 160 px", scale: 2 },
      ] },
    ],
  },
  {
    id: "ub-26",
    state: "ub-26/spring",
    name: "UB-26 · Season pieces · Spring",
    kicker: "openhora interface · world art · holidays",
    title: "Season pieces: Spring",
    credit: "New procedural code in the style of Habblaud's art (MIT, copyright 2026 Márcio Junior), commit faa1a01", // validate: allow english-only -- the copyright holder's name
    meta: "Every season has the same six elements, one of each: a plant overlay (blossoms over the leaves), a costume item (a flower crown), a rug (pale green, a flower border, a blossom medallion), a wall tint (fresh pale mint), a window (falling petals) and a prop (a watering can beside a small pot of tulips). Every pixel comes from code, exported as a PNG file at 1 file pixel for each art pixel and shown here at 4 times with crisp pixels; no image from another source is used. Decor is an overlay and a costume item only: the pieces are drawn over the room and never move or replace a desk, a seat, a plant or a walk path, and the prop stands on free floor and blocks nothing. The falling particles are outside, seen through the window glass, and never inside the room. Under reduced motion everything stands still, and the first frame of each strip is the still frame. Dark and light are one markup; the art is the same in both and only the ground behind it changes. The season follows the hemisphere of the runtime's time zone and starts on 1 March, 1 June, 1 September or 1 December (REQ-48).",
    groups: [
      { title: "The room", note: "The pale green blossom rug, the mint wall tint, the window with pink petals falling outside (frame by frame), and the monstera with the blossom overlay, alone and over the plant. The plant, its pot and its place never change.", cells: [
        { piece: "spring.rug", alt: "Rug", cap: "Rug · 96 × 64 px", scale: 4 },
        { piece: "spring.wall", alt: "Wall tint", cap: "Wall tint · 96 × 32 px", scale: 4 },
        { piece: "spring.window", alt: "Window with falling petals", cap: "Window with petals · frame 1 of 3 (still) · 32 × 24 px", scale: 4, frame: 0 },
        { piece: "spring.window", alt: "Window with falling petals", cap: "Window with petals · frame 2 of 3 · 32 × 24 px", scale: 4, frame: 1 },
        { piece: "spring.window", alt: "Window with falling petals", cap: "Window with petals · frame 3 of 3 · 32 × 24 px", scale: 4, frame: 2 },
        { piece: "spring.overlay", alt: "Plant overlay", cap: "Plant overlay alone · 27 × 40 px", scale: 4 },
        { piece: "spring.plant", alt: "Plant with its overlay", cap: "Plant with its overlay · 27 × 40 px", scale: 4 },
      ] },
      { title: "Props", note: "The season's own prop. It is decor only, blocks nothing, and stands on free floor with a soft floor shadow.", cells: [
        { piece: "spring.prop", alt: "Watering can and tulips", cap: "Watering can and tulips · 31 × 18 px", scale: 4 },
      ] },
      { title: "On the figures", note: "Ada, Bruno and Clara in a flower crown: blossoms in pink, white and yellow on a green band.", cells: [
        { piece: "spring.crown", alt: "Ada", cap: "Ada · flower crown · 24 × 34 px", scale: 4, look: "ada" },
        { piece: "spring.crown", alt: "Bruno", cap: "Bruno · flower crown · 24 × 34 px", scale: 4, look: "bruno" },
        { piece: "spring.crown", alt: "Clara", cap: "Clara · flower crown · 24 × 34 px", scale: 4, look: "clara" },
      ] },
      { title: "The sample room (2 times)", note: "The same room with no decor, and dressed for spring. Nothing moves: the desks, the seats, the plant and the paths stay where they are. The petals are the still frame.", cells: [
        { piece: "room.plain", alt: "Sample room with no decor", cap: "No decor · 192 × 160 px", scale: 2 },
        { piece: "room.spring", alt: "Sample room dressed for spring", cap: "Spring · 192 × 160 px", scale: 2 },
      ] },
    ],
  },
  {
    id: "ub-27",
    state: "ub-27/summer",
    name: "UB-27 · Season pieces · Summer",
    kicker: "openhora interface · world art · holidays",
    title: "Season pieces: Summer",
    credit: "New procedural code in the style of Habblaud's art (MIT, copyright 2026 Márcio Junior), commit faa1a01", // validate: allow english-only -- the copyright holder's name
    meta: "Every season has the same six elements, one of each: a plant overlay (red hibiscus over the leaves), a costume item (sunglasses), a rug (sand and turquoise, a wave border, a sun medallion), a wall tint (pale warm yellow), a window (a bright sun and a clear sky, with its warm light on the floor) and a prop (a surfboard leaning in a mound of sand, with a starfish). Every pixel comes from code, exported as a PNG file at 1 file pixel for each art pixel and shown here at 4 times with crisp pixels; no image from another source is used. Decor is an overlay and a costume item only: the pieces are drawn over the room and never move or replace a desk, a seat, a plant or a walk path, and the prop stands on free floor and blocks nothing.  The sun is outside, in the window view. Under reduced motion everything stands still, and the first frame of each strip is the still frame. Dark and light are one markup; the art is the same in both and only the ground behind it changes. The season follows the hemisphere of the runtime's time zone and starts on 1 March, 1 June, 1 September or 1 December (REQ-48).",
    groups: [
      { title: "The room", note: "The light rug, the pale yellow wall tint, the window with a bright sun and a clear sky, and the monstera with the hibiscus overlay, alone and over the plant. The plant, its pot and its place never change.", cells: [
        { piece: "summer.rug", alt: "Rug", cap: "Rug · 96 × 64 px", scale: 4 },
        { piece: "summer.wall", alt: "Wall tint", cap: "Wall tint · 96 × 32 px", scale: 4 },
        { piece: "summer.window", alt: "Window with the sun", cap: "Window with the sun · 32 × 24 px", scale: 4, frame: 0 },
        { piece: "summer.overlay", alt: "Plant overlay", cap: "Plant overlay alone · 27 × 40 px", scale: 4 },
        { piece: "summer.plant", alt: "Plant with its overlay", cap: "Plant with its overlay · 27 × 40 px", scale: 4 },
      ] },
      { title: "Props", note: "The season's own prop. It is decor only, blocks nothing, and stands on free floor with a soft floor shadow.", cells: [
        { piece: "summer.prop", alt: "Surfboard in a low, lumpy mound of sand", cap: "Surfboard in a low, lumpy mound of sand · 39 × 33 px", scale: 4 },
      ] },
      { title: "On the figures", note: "Ada, Bruno and Clara in sunglasses: dark lenses with a 1 px highlight and a thin frame.", cells: [
        { piece: "summer.sunglasses", alt: "Ada", cap: "Ada · sunglasses · 24 × 34 px", scale: 4, look: "ada" },
        { piece: "summer.sunglasses", alt: "Bruno", cap: "Bruno · sunglasses · 24 × 34 px", scale: 4, look: "bruno" },
        { piece: "summer.sunglasses", alt: "Clara", cap: "Clara · sunglasses · 24 × 34 px", scale: 4, look: "clara" },
      ] },
      { title: "The sample room (2 times)", note: "The same room with no decor, and dressed for summer. Nothing moves: the desks, the seats, the plant and the paths stay where they are; the window's light patch lies on the floor under the furniture.", cells: [
        { piece: "room.plain", alt: "Sample room with no decor", cap: "No decor · 192 × 160 px", scale: 2 },
        { piece: "room.summer", alt: "Sample room dressed for summer", cap: "Summer · 192 × 160 px", scale: 2 },
      ] },
    ],
  },
  {
    id: "ub-28",
    state: "ub-28/autumn",
    name: "UB-28 · Season pieces · Autumn",
    kicker: "openhora interface · world art · holidays",
    title: "Season pieces: Autumn",
    credit: "New procedural code in the style of Habblaud's art (MIT, copyright 2026 Márcio Junior), commit faa1a01", // validate: allow english-only -- the copyright holder's name
    meta: "Every season has the same six elements, one of each: a plant overlay (the leaves turned orange and red, with fallen leaves at the foot of the pot), a costume item (a knitted orange beanie), a rug (rust and ochre, a leaf border, a maple-leaf medallion), a wall tint (orange and ochre), a window (a warm brown autumn view with falling leaves) and a prop (piles of leaves). Every pixel comes from code, exported as a PNG file at 1 file pixel for each art pixel and shown here at 4 times with crisp pixels; no image from another source is used. Decor is an overlay and a costume item only: the pieces are drawn over the room and never move or replace a desk, a seat, a plant or a walk path, and the prop stands on free floor and blocks nothing. The falling particles are outside, seen through the window glass, and never inside the room. Under reduced motion everything stands still, and the first frame of each strip is the still frame. Dark and light are one markup; the art is the same in both and only the ground behind it changes. The season follows the hemisphere of the runtime's time zone and starts on 1 March, 1 June, 1 September or 1 December (REQ-48).",
    groups: [
      { title: "The room", note: "The leaf rug, the orange and ochre wall tint, the brown autumn window with leaves falling outside (frame by frame), and the monstera with the autumn overlay, alone and over the plant. The plant, its pot and its place never change.", cells: [
        { piece: "autumn.rug", alt: "Rug", cap: "Rug · 96 × 64 px", scale: 4 },
        { piece: "autumn.wall", alt: "Wall tint", cap: "Wall tint · 96 × 32 px", scale: 4 },
        { piece: "autumn.window", alt: "Window with falling leaves", cap: "Window with leaves · frame 1 of 3 (still) · 32 × 24 px", scale: 4, frame: 0 },
        { piece: "autumn.window", alt: "Window with falling leaves", cap: "Window with leaves · frame 2 of 3 · 32 × 24 px", scale: 4, frame: 1 },
        { piece: "autumn.window", alt: "Window with falling leaves", cap: "Window with leaves · frame 3 of 3 · 32 × 24 px", scale: 4, frame: 2 },
        { piece: "autumn.overlay", alt: "Plant overlay", cap: "Plant overlay alone · 27 × 40 px", scale: 4 },
        { piece: "autumn.plant", alt: "Plant with its overlay", cap: "Plant with its overlay · 27 × 40 px", scale: 4 },
      ] },
      { title: "Props", note: "The season's own prop. It is decor only, blocks nothing, and stands on free floor with a soft floor shadow.", cells: [
        { piece: "autumn.prop", alt: "Fallen leaves in a loose, low drift", cap: "Fallen leaves in a loose, low drift · 48 × 11 px", scale: 4 },
      ] },
      { title: "On the figures", note: "Ada, Bruno and Clara in a knitted orange beanie with a folded cuff and a small pom-pom.", cells: [
        { piece: "autumn.beanie", alt: "Ada", cap: "Ada · beanie · 24 × 34 px", scale: 4, look: "ada" },
        { piece: "autumn.beanie", alt: "Bruno", cap: "Bruno · beanie · 24 × 34 px", scale: 4, look: "bruno" },
        { piece: "autumn.beanie", alt: "Clara", cap: "Clara · beanie · 24 × 34 px", scale: 4, look: "clara" },
      ] },
      { title: "The sample room (2 times)", note: "The same room with no decor, and dressed for autumn. Nothing moves: the desks, the seats, the plant and the paths stay where they are. The leaves are the still frame.", cells: [
        { piece: "room.plain", alt: "Sample room with no decor", cap: "No decor · 192 × 160 px", scale: 2 },
        { piece: "room.autumn", alt: "Sample room dressed for autumn", cap: "Autumn · 192 × 160 px", scale: 2 },
      ] },
    ],
  },
  {
    id: "ub-29",
    state: "ub-29/winter",
    name: "UB-29 · Season pieces · Winter",
    kicker: "openhora interface · world art · holidays",
    title: "Season pieces: Winter",
    credit: "New procedural code in the style of Habblaud's art (MIT, copyright 2026 Márcio Junior), commit faa1a01 and its window snow, ported", // validate: allow english-only -- the copyright holder's name
    meta: "Every season has the same six elements, one of each: a plant overlay (frost and a little snow on the leaves), a costume item (a knitted scarf), a rug (ice-blue and white, a snowflake border, a snowflake medallion), a wall tint (pale cold blue, under a very light cool wash over the whole room: " + "#" + "b9d3f5 at 7 percent alpha, low enough to keep every piece readable), a window (a deep dusk with falling snow and snow on the sill) and a prop (a snowman in a teal top hat, on a patch of snow). Every pixel comes from code, exported as a PNG file at 1 file pixel for each art pixel and shown here at 4 times with crisp pixels; no image from another source is used. Decor is an overlay and a costume item only: the pieces are drawn over the room and never move or replace a desk, a seat, a plant or a walk path, and the prop stands on free floor and blocks nothing. The falling particles are outside, seen through the window glass, and never inside the room. Under reduced motion everything stands still, and the first frame of each strip is the still frame. Dark and light are one markup; the art is the same in both and only the ground behind it changes. The season follows the hemisphere of the runtime's time zone and starts on 1 March, 1 June, 1 September or 1 December (REQ-48).",  // the board names the wash's colour in its words: copy, split so it is not read as a colour of the page
    groups: [
      { title: "The room", note: "The snowflake rug, the pale cold wall tint, the dusk window with snow falling outside and resting on the sill (frame by frame), and the monstera with the frost overlay, alone and over the plant. The plant, its pot and its place never change.", cells: [
        { piece: "winter.rug", alt: "Rug", cap: "Rug · 96 × 64 px", scale: 4 },
        { piece: "winter.wall", alt: "Wall tint", cap: "Wall tint · 96 × 32 px", scale: 4 },
        { piece: "winter.window", alt: "Window with falling snow", cap: "Window with snow · frame 1 of 3 (still) · 32 × 24 px", scale: 4, frame: 0 },
        { piece: "winter.window", alt: "Window with falling snow", cap: "Window with snow · frame 2 of 3 · 32 × 24 px", scale: 4, frame: 1 },
        { piece: "winter.window", alt: "Window with falling snow", cap: "Window with snow · frame 3 of 3 · 32 × 24 px", scale: 4, frame: 2 },
        { piece: "winter.overlay", alt: "Plant overlay", cap: "Plant overlay alone · 27 × 40 px", scale: 4 },
        { piece: "winter.plant", alt: "Plant with its overlay", cap: "Plant with its overlay · 27 × 40 px", scale: 4 },
      ] },
      { title: "Props", note: "The season's own prop. It is decor only, blocks nothing, and stands on free floor with a soft floor shadow.", cells: [
        { piece: "winter.prop", alt: "Snowman", cap: "Snowman · 30 × 37 px", scale: 4 },
        { piece: "winter.snow-pile", alt: "Snow pile", cap: "Snow pile (inside the office, on free floor) · 28 × 14 px", scale: 4 },
      ] },
      { title: "On the figures", note: "Ada, Bruno and Clara in a knitted scarf round the neck, with one end hanging.", cells: [
        { piece: "winter.scarf", alt: "Ada", cap: "Ada · scarf · 24 × 34 px", scale: 4, look: "ada" },
        { piece: "winter.scarf", alt: "Bruno", cap: "Bruno · scarf · 24 × 34 px", scale: 4, look: "bruno" },
        { piece: "winter.scarf", alt: "Clara", cap: "Clara · scarf · 24 × 34 px", scale: 4, look: "clara" },
      ] },
      { title: "The sample room (2 times)", note: "The same room with no decor, and dressed for winter, under the cold wash. Nothing moves: the desks, the seats, the plant and the paths stay where they are. The snow is the still frame.", cells: [
        { piece: "room.plain", alt: "Sample room with no decor", cap: "No decor · 192 × 160 px", scale: 2 },
        { piece: "room.winter", alt: "Sample room dressed for winter", cap: "Winter · 192 × 160 px", scale: 2 },
      ] },
    ],
  },
  {
    id: "ub-30",
    state: "ub-30/outdoor-pieces",
    name: "UB-30 · Outdoor pieces",
    kicker: "openhora interface · world art · holidays",
    title: "Outdoor pieces: every date",
    credit: "New procedural code in the style of Habblaud's art (MIT, copyright 2026 Márcio Junior), commit faa1a01", // validate: allow english-only -- the copyright holder's name
    meta: "The outside of the Northwind building is dressed in four places, with the same grid for every date: the lawn, the trees, the street lamps and pavement, and the patio (the wooden deck with the two umbrellas, right of the building). Each date has its own pieces, and the other cells stay as they are. Every piece is an overlay: no tree, lamp, hedge, bench, path, umbrella or road moves, is removed or is replaced (REQ-62); a tree keeps its trunk, its place and its outline, and only its crown is recoloured or overlaid. The outside never takes the winter cool wash, which stays inside. Every pixel comes from code, exported as a PNG file at 1 file pixel for each art pixel and shown here at 4 times with crisp pixels. Dark and light are one markup; the art is the same in both and only the ground behind it changes.",
    groups: [
      { title: "Christmas", note: "Snow on the lawn, the tree tops, the hedges and along the pavement edge (as in winter), four snowmen, string lights on the five trees nearest the entrance, coloured lights wound round every street lamp, and a wreath on the entrance sign.", cells: [
        { piece: "out.lawn-snow", alt: "Lawn, snow", cap: "Lawn, snow · 64 × 32 px", scale: 4 },
        { piece: "winter.prop", alt: "Snowman (the approved prop)", cap: "Snowman (the approved prop) · 30 × 37 px", scale: 4 },
        { piece: "out.tree-snow", alt: "Snowy round tree", cap: "Snowy round tree · 36 × 48 px", scale: 4 },
        { piece: "out.tree-lights", alt: "Round tree, snow and string lights", cap: "Round tree, snow and string lights · 36 × 48 px", scale: 4 },
        { piece: "out.hedge-snow", alt: "Snowy hedge", cap: "Snowy hedge · 34 × 16 px", scale: 4 },
        { piece: "out.snow-bank", alt: "Snow bank segment", cap: "Snow bank segment · 96 × 20 px", scale: 4 },
        { piece: "christmas.snow-pile", alt: "Snow pile (inside the office)", cap: "Snow pile (inside the office) · 28 × 14 px", scale: 4 },
        { piece: "out.lamp-lights", alt: "Lamp with lights", cap: "Lamp with lights · 10 × 36 px", scale: 4 },
        { piece: "out.sign-wreath", alt: "Entrance sign (Oh) with the wreath", cap: "Entrance sign (Oh) with the wreath · 14 × 34 px", scale: 4 },
      ] },
      { title: "Halloween", note: "Six lit jack-o-lanterns (11 px wide, with ribs, a stem, a carved face lit from inside and a glow on the ground) along both sides of the entrance path, an orb web with a tiny spider hanging at the lower edge of the crown in about one tree in five, and five bats at 70 percent of the approved bat over the trees nearest the building (never over it). The outside takes a dusk grade (round 7b): the lawn, the round trees, the pines, the bushes, the hedges, the flower beds, the benches, the pavement and the road are all about 25 percent desaturated and 25 percent shifted towards a grey purple, so it reads as evening; the inside of the building is untouched, and the new pieces below are drawn over the grade so they keep their colours. Added to the older pieces: a garland of 1 px orange and purple bulbs wound round all ten street lamp posts, a warm orange lamp head with a small soft orange pool of light on the pavement under each lamp, and a small paper jack-o-lantern (5 × 5 px) hanging from every other lamp; a pale cobweb over one hedge in three and a small unlit pumpkin with a stem behind every other hedge on the lawn side; twelve tombstones (9 to 11 px tall, rounded or cross-topped, no text, some in groups of 2 or 3) on the lawn below the road and beside the building, never on a path.", cells: [
        { piece: "out.path-lantern", alt: "Path jack-o-lantern", cap: "Path jack-o-lantern · 23 × 17 px", scale: 4 },
        { piece: "out.tree-cobweb", alt: "Tree with a cobweb", cap: "Tree with a cobweb · 36 × 48 px", scale: 4 },
        { piece: "out.bat-small", alt: "Bat, 70 percent", cap: "Bat, 70 percent · 27 × 13 px", scale: 4 },
        { piece: "out.lamp-halloween", alt: "Street lamp with Halloween lights, an orange glow and a lantern", cap: "Lamp, Halloween lights, orange glow and lantern · 20 × 34 px", scale: 4 },
        { piece: "out.hedge-cobweb", alt: "Hedge with a cobweb", cap: "Hedge with a cobweb · 34 × 16 px", scale: 4 },
        { piece: "out.hedge-pumpkin", alt: "Hedge pumpkin", cap: "Hedge pumpkin · 9 × 9 px", scale: 4 },
        { piece: "out.tomb-rounded", alt: "Tombstone, rounded", cap: "Tombstone, rounded · 14 × 16 px", scale: 4 },
        { piece: "out.tomb-cross", alt: "Tombstone, cross", cap: "Tombstone, cross · 14 × 16 px", scale: 4 },
        { piece: "out.lawn-dusk", alt: "Lawn, Halloween dusk grade", cap: "Lawn, dusk grade · 64 × 32 px", scale: 4 },
      ] },
      { title: "Carnival", note: "Streamers and pennant lines strung between neighbouring street lamps, sagging, and confetti on the pavement on both sides of the road.", cells: [
        { piece: "out.lamp-pair", alt: "Lamp pair with streamers and pennants", cap: "Lamp pair with streamers and pennants · 168 × 33 px", scale: 4 },
        { piece: "out.pave-confetti", alt: "Pavement confetti", cap: "Pavement confetti · 64 × 32 px", scale: 4 },
      ] },
      { title: "Festa Junina", note: "A line of paper flags and paper lanterns strung over the patio from two thin poles at its corners, and a bonfire on the patio boards.", cells: [
        { piece: "out.patio-line", alt: "Patio line with its poles", cap: "Patio line with its poles · 168 × 37 px", scale: 4 },
        { piece: "june.bonfire", alt: "Bonfire (the approved piece, still frame)", cap: "Bonfire (the approved piece, still frame) · 26 × 24 px", scale: 4, frame: 0 },
      ] },
      { title: "Spring", note: "Small flowers dotted on the lawn, sparse and never on a path, and blossoms on the round trees; the pines stay green.", cells: [
        { piece: "out.lawn-flowers", alt: "Lawn, flowers", cap: "Lawn, flowers · 64 × 32 px", scale: 4 },
        { piece: "out.tree-blossoms", alt: "Round tree, blossoms", cap: "Round tree, blossoms · 36 × 48 px", scale: 4 },
      ] },
      { title: "Summer", note: "The lawn a little brighter and warmer, five sunflowers by the hedges along the pavement, and a beach towel a person lies on, on the patio boards beside an umbrella, seen in the same three-quarter view as the umbrellas (about 32 × 15 px, turned a little, its depth about half its width): five clean wide bands (turquoise, cream, coral, cream, turquoise), a rim in shadow along the near and right edges, a highlight along the far and left, one or two very subtle wrinkles, one flat folded corner with its shadow, and a soft contact shadow in the umbrella bases' colour, with a pair of small flip-flops and a bottle of sunscreen.", cells: [
        { piece: "out.lawn-plain", alt: "Lawn, plain", cap: "Lawn, plain · 64 × 32 px", scale: 4 },
        { piece: "out.lawn-summer", alt: "Lawn, summer tint", cap: "Lawn, summer tint · 64 × 32 px", scale: 4 },
        { piece: "out.sunflower", alt: "Sunflower", cap: "Sunflower · 9 × 15 px", scale: 4 },
        { piece: "out.towel", alt: "Beach towel a person lies on, three-quarter view, with flip-flops and sunscreen", cap: "Beach towel, three-quarter view, with flip-flops and sunscreen · 46 × 26 px", scale: 4 },
      ] },
      { title: "Autumn", note: "The lawn dried to a brown-olive tint, many fallen leaves in browns, rust and ochre, densest under the round trees and sparse on the pavement; the round trees orange, red, ochre or mostly brown, the pines a darker olive green. Round 7: every hedge, the small round bushes and the flower beds are recoloured to match the lawn (hedges in brown-olive, rust or ochre, four tones, outline and shading kept; beds with dry brown stems and flowers), so no green is left in the hedge row.", cells: [
        { piece: "out.lawn-leaves", alt: "Lawn, leaves", cap: "Lawn, leaves · 64 × 32 px", scale: 4 },
        { piece: "out.tree-orange", alt: "Round tree, orange", cap: "Round tree, orange · 36 × 48 px", scale: 4 },
        { piece: "out.tree-red", alt: "Round tree, red", cap: "Round tree, red · 36 × 48 px", scale: 4 },
        { piece: "out.tree-ochre", alt: "Round tree, ochre", cap: "Round tree, ochre · 36 × 48 px", scale: 4 },
        { piece: "out.tree-brown", alt: "Round tree, brown", cap: "Round tree, brown · 36 × 48 px", scale: 4 },
        { piece: "out.pine-olive", alt: "Pine, darker olive", cap: "Pine, darker olive · 28 × 48 px", scale: 4 },
        { piece: "out.pave-leaves", alt: "Pavement leaves", cap: "Pavement leaves · 64 × 32 px", scale: 4 },
        { piece: "out.hedge-olive", alt: "Autumn hedge, brown-olive", cap: "Autumn hedge, brown-olive · 34 × 16 px", scale: 4 },
        { piece: "out.hedge-rust", alt: "Autumn hedge, rust", cap: "Autumn hedge, rust · 34 × 16 px", scale: 4 },
        { piece: "out.hedge-ochre", alt: "Autumn hedge, ochre", cap: "Autumn hedge, ochre · 34 × 16 px", scale: 4 },
        { piece: "out.bed-dry", alt: "Flower bed, dry", cap: "Flower bed, dry · 30 × 14 px", scale: 4 },
      ] },
      { title: "Winter", note: "Snow on the lawn, white and pale blue with a little green showing in patches; snow on the tops of every crown, on the pines' tiers and on the hedges; snow banks along the pavement's outer edge. The paths, the pavement and the road stay clear.", cells: [
        { piece: "out.lawn-snow", alt: "Lawn, snow", cap: "Lawn, snow · 64 × 32 px", scale: 4 },
        { piece: "out.tree-snow", alt: "Snowy round tree", cap: "Snowy round tree · 36 × 48 px", scale: 4 },
        { piece: "out.pine-snow", alt: "Snowy pine", cap: "Snowy pine · 28 × 48 px", scale: 4 },
        { piece: "out.hedge-snow", alt: "Snowy hedge", cap: "Snowy hedge · 34 × 16 px", scale: 4 },
        { piece: "out.snow-bank", alt: "Snow bank segment", cap: "Snow bank segment · 96 × 20 px", scale: 4 },
        { piece: "christmas.snow-pile", alt: "Snow pile (inside the office)", cap: "Snow pile (inside the office) · 28 × 14 px", scale: 4 },
      ] },
    ],
  },
  {
    id: "ub-31",
    state: "ub-31/outdoor-building",
    name: "UB-31 · Outdoor building",
    kicker: "openhora interface · world art · holidays",
    title: "Outdoor building: every date",
    credit: "New procedural code in the style of Habblaud's art (MIT, copyright 2026 Márcio Junior), commit faa1a01", // validate: allow english-only -- the copyright holder's name
    meta: "The lower row of the building (the toilets, the break room and Marketing), the patio, the hedges, the street and the lawn below, for each date, at 1 time (x 160 to 1504, y 520 to 1104 of the picture, 1344 × 584). The pieces of each date are on UB-30. Dark pane only: both panes would pass the 8000 px cap.",
    groups: [
      { title: "The outside of the building (1 time)", note: "Nothing inside is changed from round 4; only the outside is added (round 5b). Round 7 changes Halloween (the whole outside graded to dusk, orange lamp heads and light pools, lamp lights and lanterns, cobwebs and pumpkins at the hedges, twelve tombstones), Autumn (brown hedges, bushes and flower beds) and Summer (the beach towel in the three-quarter view and the lumpy sand mound).", cells: [
        { piece: "building.christmas", alt: "The outside of the building dressed for Christmas", cap: "Christmas · 1344 × 584 px", scale: 1 },
        { piece: "building.halloween", alt: "The outside of the building dressed for Halloween", cap: "Halloween · 1344 × 584 px", scale: 1 },
        { piece: "building.carnival", alt: "The outside of the building dressed for Carnival", cap: "Carnival · 1344 × 584 px", scale: 1 },
        { piece: "building.june", alt: "The outside of the building dressed for Festa Junina", cap: "Festa Junina · 1344 × 584 px", scale: 1 },
        { piece: "building.spring", alt: "The outside of the building dressed for Spring", cap: "Spring · 1344 × 584 px", scale: 1 },
        { piece: "building.summer", alt: "The outside of the building dressed for Summer", cap: "Summer · 1344 × 584 px", scale: 1 },
        { piece: "building.autumn", alt: "The outside of the building dressed for Autumn", cap: "Autumn · 1344 × 584 px", scale: 1 },
        { piece: "building.winter", alt: "The outside of the building dressed for Winter", cap: "Winter · 1344 × 584 px", scale: 1 },
      ] },
    ],
  },
]);
