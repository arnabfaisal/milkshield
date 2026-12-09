/**
 * Areas a farmer can choose. The six dairy-belt unions (used by the processor
 * dashboard demo) come first, then all 64 districts of Bangladesh grouped by division.
 * Coordinates live in the backend registry (backend/app/db/seed_unions.py); the
 * weather API looks each area up by its id.
 */
export type DivisionId =
  | "dhaka"
  | "chattogram"
  | "rajshahi"
  | "khulna"
  | "barishal"
  | "sylhet"
  | "rangpur"
  | "mymensingh";

export interface FarmerArea {
  unionId: string;
  labelBn: string;
  labelEn: string;
  division: DivisionId;
}

export const DIVISIONS_BN: Record<DivisionId, string> = {"dhaka": "ঢাকা বিভাগ", "chattogram": "চট্টগ্রাম বিভাগ", "rajshahi": "রাজশাহী বিভাগ", "khulna": "খুলনা বিভাগ", "barishal": "বরিশাল বিভাগ", "sylhet": "সিলেট বিভাগ", "rangpur": "রংপুর বিভাগ", "mymensingh": "ময়মনসিংহ বিভাগ"};

/** Dairy-belt unions with a richer demo history on the processor dashboard. */
export const DAIRY_BELT_UNIONS: readonly FarmerArea[] = [
  { unionId: "shahjadpur", labelBn: "শাহজাদপুর, সিরাজগঞ্জ", labelEn: "Shahjadpur, Sirajganj", division: "rajshahi" },
  { unionId: "bera", labelBn: "বেড়া, পাবনা", labelEn: "Bera, Pabna", division: "rajshahi" },
  { unionId: "sherpur", labelBn: "শেরপুর, বগুড়া", labelEn: "Sherpur, Bogura", division: "rajshahi" },
  { unionId: "savar", labelBn: "সাভার, ঢাকা", labelEn: "Savar, Dhaka", division: "dhaka" },
  { unionId: "sirajdikhan", labelBn: "সিরাজদিখান, মুন্সীগঞ্জ", labelEn: "Sirajdikhan, Munshiganj", division: "dhaka" },
  { unionId: "patiya", labelBn: "পটিয়া, চট্টগ্রাম", labelEn: "Patiya, Chattogram", division: "chattogram" },
];

/** All 64 districts (district-headquarters weather). */
export const DISTRICT_AREAS: readonly FarmerArea[] = [
  { unionId: "dist_dhaka", labelBn: "ঢাকা", labelEn: "Dhaka", division: "dhaka" },
  { unionId: "dist_gazipur", labelBn: "গাজীপুর", labelEn: "Gazipur", division: "dhaka" },
  { unionId: "dist_narayanganj", labelBn: "নারায়ণগঞ্জ", labelEn: "Narayanganj", division: "dhaka" },
  { unionId: "dist_narsingdi", labelBn: "নরসিংদী", labelEn: "Narsingdi", division: "dhaka" },
  { unionId: "dist_munshiganj", labelBn: "মুন্সীগঞ্জ", labelEn: "Munshiganj", division: "dhaka" },
  { unionId: "dist_manikganj", labelBn: "মানিকগঞ্জ", labelEn: "Manikganj", division: "dhaka" },
  { unionId: "dist_tangail", labelBn: "টাঙ্গাইল", labelEn: "Tangail", division: "dhaka" },
  { unionId: "dist_kishoreganj", labelBn: "কিশোরগঞ্জ", labelEn: "Kishoreganj", division: "dhaka" },
  { unionId: "dist_faridpur", labelBn: "ফরিদপুর", labelEn: "Faridpur", division: "dhaka" },
  { unionId: "dist_gopalganj", labelBn: "গোপালগঞ্জ", labelEn: "Gopalganj", division: "dhaka" },
  { unionId: "dist_madaripur", labelBn: "মাদারীপুর", labelEn: "Madaripur", division: "dhaka" },
  { unionId: "dist_rajbari", labelBn: "রাজবাড়ী", labelEn: "Rajbari", division: "dhaka" },
  { unionId: "dist_shariatpur", labelBn: "শরীয়তপুর", labelEn: "Shariatpur", division: "dhaka" },
  { unionId: "dist_chattogram", labelBn: "চট্টগ্রাম", labelEn: "Chattogram", division: "chattogram" },
  { unionId: "dist_coxs_bazar", labelBn: "কক্সবাজার", labelEn: "Cox's Bazar", division: "chattogram" },
  { unionId: "dist_cumilla", labelBn: "কুমিল্লা", labelEn: "Cumilla", division: "chattogram" },
  { unionId: "dist_feni", labelBn: "ফেনী", labelEn: "Feni", division: "chattogram" },
  { unionId: "dist_brahmanbaria", labelBn: "ব্রাহ্মণবাড়িয়া", labelEn: "Brahmanbaria", division: "chattogram" },
  { unionId: "dist_chandpur", labelBn: "চাঁদপুর", labelEn: "Chandpur", division: "chattogram" },
  { unionId: "dist_lakshmipur", labelBn: "লক্ষ্মীপুর", labelEn: "Lakshmipur", division: "chattogram" },
  { unionId: "dist_noakhali", labelBn: "নোয়াখালী", labelEn: "Noakhali", division: "chattogram" },
  { unionId: "dist_khagrachhari", labelBn: "খাগড়াছড়ি", labelEn: "Khagrachhari", division: "chattogram" },
  { unionId: "dist_rangamati", labelBn: "রাঙ্গামাটি", labelEn: "Rangamati", division: "chattogram" },
  { unionId: "dist_bandarban", labelBn: "বান্দরবান", labelEn: "Bandarban", division: "chattogram" },
  { unionId: "dist_rajshahi", labelBn: "রাজশাহী", labelEn: "Rajshahi", division: "rajshahi" },
  { unionId: "dist_bogura", labelBn: "বগুড়া", labelEn: "Bogura", division: "rajshahi" },
  { unionId: "dist_pabna", labelBn: "পাবনা", labelEn: "Pabna", division: "rajshahi" },
  { unionId: "dist_sirajganj", labelBn: "সিরাজগঞ্জ", labelEn: "Sirajganj", division: "rajshahi" },
  { unionId: "dist_natore", labelBn: "নাটোর", labelEn: "Natore", division: "rajshahi" },
  { unionId: "dist_naogaon", labelBn: "নওগাঁ", labelEn: "Naogaon", division: "rajshahi" },
  { unionId: "dist_joypurhat", labelBn: "জয়পুরহাট", labelEn: "Joypurhat", division: "rajshahi" },
  { unionId: "dist_chapainawabganj", labelBn: "চাঁপাইনবাবগঞ্জ", labelEn: "Chapainawabganj", division: "rajshahi" },
  { unionId: "dist_khulna", labelBn: "খুলনা", labelEn: "Khulna", division: "khulna" },
  { unionId: "dist_jashore", labelBn: "যশোর", labelEn: "Jashore", division: "khulna" },
  { unionId: "dist_satkhira", labelBn: "সাতক্ষীরা", labelEn: "Satkhira", division: "khulna" },
  { unionId: "dist_bagerhat", labelBn: "বাগেরহাট", labelEn: "Bagerhat", division: "khulna" },
  { unionId: "dist_kushtia", labelBn: "কুষ্টিয়া", labelEn: "Kushtia", division: "khulna" },
  { unionId: "dist_meherpur", labelBn: "মেহেরপুর", labelEn: "Meherpur", division: "khulna" },
  { unionId: "dist_chuadanga", labelBn: "চুয়াডাঙ্গা", labelEn: "Chuadanga", division: "khulna" },
  { unionId: "dist_jhenaidah", labelBn: "ঝিনাইদহ", labelEn: "Jhenaidah", division: "khulna" },
  { unionId: "dist_magura", labelBn: "মাগুরা", labelEn: "Magura", division: "khulna" },
  { unionId: "dist_narail", labelBn: "নড়াইল", labelEn: "Narail", division: "khulna" },
  { unionId: "dist_barishal", labelBn: "বরিশাল", labelEn: "Barishal", division: "barishal" },
  { unionId: "dist_bhola", labelBn: "ভোলা", labelEn: "Bhola", division: "barishal" },
  { unionId: "dist_patuakhali", labelBn: "পটুয়াখালী", labelEn: "Patuakhali", division: "barishal" },
  { unionId: "dist_pirojpur", labelBn: "পিরোজপুর", labelEn: "Pirojpur", division: "barishal" },
  { unionId: "dist_jhalokati", labelBn: "ঝালকাঠি", labelEn: "Jhalokati", division: "barishal" },
  { unionId: "dist_barguna", labelBn: "বরগুনা", labelEn: "Barguna", division: "barishal" },
  { unionId: "dist_sylhet", labelBn: "সিলেট", labelEn: "Sylhet", division: "sylhet" },
  { unionId: "dist_moulvibazar", labelBn: "মৌলভীবাজার", labelEn: "Moulvibazar", division: "sylhet" },
  { unionId: "dist_habiganj", labelBn: "হবিগঞ্জ", labelEn: "Habiganj", division: "sylhet" },
  { unionId: "dist_sunamganj", labelBn: "সুনামগঞ্জ", labelEn: "Sunamganj", division: "sylhet" },
  { unionId: "dist_rangpur", labelBn: "রংপুর", labelEn: "Rangpur", division: "rangpur" },
  { unionId: "dist_dinajpur", labelBn: "দিনাজপুর", labelEn: "Dinajpur", division: "rangpur" },
  { unionId: "dist_gaibandha", labelBn: "গাইবান্ধা", labelEn: "Gaibandha", division: "rangpur" },
  { unionId: "dist_kurigram", labelBn: "কুড়িগ্রাম", labelEn: "Kurigram", division: "rangpur" },
  { unionId: "dist_lalmonirhat", labelBn: "লালমনিরহাট", labelEn: "Lalmonirhat", division: "rangpur" },
  { unionId: "dist_nilphamari", labelBn: "নীলফামারী", labelEn: "Nilphamari", division: "rangpur" },
  { unionId: "dist_panchagarh", labelBn: "পঞ্চগড়", labelEn: "Panchagarh", division: "rangpur" },
  { unionId: "dist_thakurgaon", labelBn: "ঠাকুরগাঁও", labelEn: "Thakurgaon", division: "rangpur" },
  { unionId: "dist_mymensingh", labelBn: "ময়মনসিংহ", labelEn: "Mymensingh", division: "mymensingh" },
  { unionId: "dist_jamalpur", labelBn: "জামালপুর", labelEn: "Jamalpur", division: "mymensingh" },
  { unionId: "dist_netrokona", labelBn: "নেত্রকোনা", labelEn: "Netrokona", division: "mymensingh" },
  { unionId: "dist_sherpur", labelBn: "শেরপুর", labelEn: "Sherpur", division: "mymensingh" },
];

export const ALL_FARMER_AREAS: readonly FarmerArea[] = [...DAIRY_BELT_UNIONS, ...DISTRICT_AREAS];

export function findFarmerArea(unionId: string): FarmerArea | undefined {
  return ALL_FARMER_AREAS.find((area) => area.unionId === unionId);
}
