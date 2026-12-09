import { describe, expect, it } from "vitest";
import { ALL_FARMER_AREAS, DISTRICT_AREAS, DIVISIONS_BN, findFarmerArea } from "@/lib/areas";

describe("farmer area list", () => {
  it("lists all 64 districts across the 8 divisions with Bangla names", () => {
    expect(DISTRICT_AREAS).toHaveLength(64);
    expect(Object.keys(DIVISIONS_BN)).toHaveLength(8);
    const perDivision = Object.fromEntries(
      Object.keys(DIVISIONS_BN).map((division) => [
        division,
        DISTRICT_AREAS.filter((area) => area.division === division).length,
      ])
    );
    expect(perDivision).toEqual({
      dhaka: 13,
      chattogram: 11,
      rajshahi: 8,
      khulna: 10,
      barishal: 6,
      sylhet: 4,
      rangpur: 8,
      mymensingh: 4,
    });
    for (const area of DISTRICT_AREAS) {
      expect(area.unionId).toMatch(/^dist_[a-z_]+$/);
      expect(area.labelBn).toMatch(/[ঀ-৿]/);
    }
  });

  it("keeps ids unique and resolvable, including the dairy-belt unions", () => {
    const ids = ALL_FARMER_AREAS.map((area) => area.unionId);
    expect(new Set(ids).size).toBe(ids.length);
    expect(findFarmerArea("shahjadpur")?.labelBn).toContain("শাহজাদপুর");
    expect(findFarmerArea("dist_sirajganj")?.labelBn).toBe("সিরাজগঞ্জ");
  });
});
