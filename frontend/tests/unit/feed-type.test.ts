import { describe, expect, it } from "vitest";
import { MOCK_ADVISORY_REGISTRY } from "@/lib/api/mockAdapter";
import {
  DAMAGE_ANSWERS,
  FEED_TYPE_OPTIONS,
  STORAGE_ANSWERS,
  UNVERIFIED_DAMAGE_PROXY_PCT,
  damagePctForAnswer,
  getFeedTypeOption,
  isPhotoCheckedFeed,
  resolveStorageOnlyTier,
  storageOnlyScriptId,
} from "@/lib/kinetics/feedTypes";
import { computeLocalKinetics } from "@/lib/kinetics/localKinetics";
import { FeedTypeSchema } from "@/types/api";

const humidMonsoon = { storageDays: 21, tempC: 32, rhPct: 86, intervention: "none" as const };
const coolDry = { storageDays: 3, tempC: 20, rhPct: 55, intervention: "none" as const };

describe("feed type selector", () => {
  it("offers every feed type the scan API accepts, and only maize has a photo model", () => {
    expect(FEED_TYPE_OPTIONS.map((option) => option.id).sort()).toEqual(
      [...FeedTypeSchema.options].sort()
    );
    expect(isPhotoCheckedFeed("maize")).toBe(true);
    expect(isPhotoCheckedFeed("oilcake")).toBe(false);
    expect(isPhotoCheckedFeed("mixed")).toBe(false);
  });

  it("mirrors the backend substrate susceptibility constants", () => {
    expect(getFeedTypeOption("maize").susceptibility).toBe(1.0);
    expect(getFeedTypeOption("mixed").susceptibility).toBe(1.12);
    expect(getFeedTypeOption("oilcake").susceptibility).toBe(1.42);
  });

  it("projects more milk AFM1 for oilcake than maize under the same storage and weather", () => {
    const base = { damagedKernelPct: UNVERIFIED_DAMAGE_PROXY_PCT, ...humidMonsoon };
    const maize = computeLocalKinetics({ ...base, feedSusceptibility: 1.0 });
    const mixed = computeLocalKinetics({ ...base, feedSusceptibility: 1.12 });
    const oilcake = computeLocalKinetics({ ...base, feedSusceptibility: 1.42 });
    expect(mixed.projectedMilkAfm1NgL).toBeGreaterThan(maize.projectedMilkAfm1NgL);
    expect(oilcake.projectedMilkAfm1NgL).toBeGreaterThan(mixed.projectedMilkAfm1NgL);
  });

  it("never shows GREEN without a photo check and abstains without weather", () => {
    const cool = computeLocalKinetics({
      damagedKernelPct: UNVERIFIED_DAMAGE_PROXY_PCT,
      ...coolDry,
      feedSusceptibility: 1.12,
    });
    expect(resolveStorageOnlyTier({ weatherAvailable: true, kineticsTier: cool.tier })).toBe(
      "AMBER"
    );
    expect(resolveStorageOnlyTier({ weatherAvailable: true, kineticsTier: "GREEN" })).toBe(
      "AMBER"
    );
    expect(resolveStorageOnlyTier({ weatherAvailable: false, kineticsTier: "RED" })).toBe(
      "ABSTAIN"
    );

    const humid = computeLocalKinetics({
      damagedKernelPct: UNVERIFIED_DAMAGE_PROXY_PCT,
      ...humidMonsoon,
      feedSusceptibility: 1.42,
    });
    expect(resolveStorageOnlyTier({ weatherAvailable: true, kineticsTier: humid.tier })).toBe(
      "RED"
    );
  });

  it("uses feed-agnostic fixed scripts that are not synced", () => {
    expect(storageOnlyScriptId("ABSTAIN")).toBe("MS_ABSTAIN_WEATHER_01");
    expect(storageOnlyScriptId("AMBER")).toBe("MS_AMBER_01");
    expect(storageOnlyScriptId("RED")).toBe("MS_RED_FEED_01");

    const red = MOCK_ADVISORY_REGISTRY.scripts.MS_RED_FEED_01;
    expect(red.tier).toBe("RED");
    expect(red.allow_sync).toBe(false);
    expect(red.bangla_text).toContain("এই খাদ্য");
    expect(red.bangla_text).not.toContain("ভুট্টা");
    expect(red.audio_asset_path).toBe("/audio/bn/red_feed_01.ogg");
  });
});

describe("storage and visible-damage questions", () => {
  const susceptibility = { oilcake: 1.42, mixed: 1.12 } as const;
  const tierFor = (
    damage: (typeof DAMAGE_ANSWERS)[number]["id"],
    days: number,
    feed: keyof typeof susceptibility,
    weather = { tempC: 20, rhPct: 55 }
  ) =>
    resolveStorageOnlyTier({
      weatherAvailable: true,
      kineticsTier: computeLocalKinetics({
        damagedKernelPct: damagePctForAnswer(damage),
        storageDays: days,
        ...weather,
        intervention: "none",
        feedSusceptibility: susceptibility[feed],
      }).tier,
    });

  it("offers increasing storage times and damage shares", () => {
    const days = STORAGE_ANSWERS.map((answer) => answer.days);
    expect(days).toEqual([...days].sort((a, b) => a - b));
    const shares = DAMAGE_ANSWERS.map((answer) => answer.damagePct);
    expect(shares).toEqual([...shares].sort((a, b) => a - b));
    expect(DAMAGE_ANSWERS.map((answer) => answer.labelBn)).toEqual([
      "দেখা যায় না",
      "অল্প",
      "চার ভাগের এক ভাগ",
      "অর্ধেক বা বেশি",
    ]);
  });

  it("never treats 'none visible' as zero damage", () => {
    expect(damagePctForAnswer("none")).toBe(UNVERIFIED_DAMAGE_PROXY_PCT);
    expect(damagePctForAnswer(null)).toBe(UNVERIFIED_DAMAGE_PROXY_PCT);
    for (const storage of STORAGE_ANSWERS) {
      for (const feed of ["oilcake", "mixed"] as const) {
        expect(tierFor("none", storage.days, feed)).not.toBe("GREEN");
      }
    }
  });

  it("calls a quarter or more of visibly bad feed RED even when cool and fresh", () => {
    for (const feed of ["oilcake", "mixed"] as const) {
      expect(tierFor("quarter", 4, feed)).toBe("RED");
      expect(tierFor("half", 4, feed)).toBe("RED");
      expect(tierFor("little", 4, feed)).toBe("AMBER");
    }
  });

  it("raises risk with longer storage in humid weather", () => {
    const humid = { tempC: 32, rhPct: 88 };
    const afm1 = (days: number) =>
      computeLocalKinetics({
        damagedKernelPct: damagePctForAnswer("little"),
        storageDays: days,
        ...humid,
        intervention: "none",
        feedSusceptibility: susceptibility.oilcake,
      }).projectedMilkAfm1NgL;
    const [short, mid, long] = STORAGE_ANSWERS.map((answer) => afm1(answer.days));
    expect(mid).toBeGreaterThan(short);
    expect(long).toBeGreaterThan(mid);
  });
});
