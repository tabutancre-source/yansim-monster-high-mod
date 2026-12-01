using System;
using HarmonyLib;

namespace MonsterHighMod
{
    [HarmonyPatch(typeof(YandereScript))]
    internal static class YanderePatches
    {
        [HarmonyPostfix]
        [HarmonyPatch("Start")]
        private static void Postfix_Start(YandereScript __instance)
        {
            try
            {
                Plugin.EnsureControllerAlive("Harmony.YandereScript.Start");
                ClawdeenController.Instance?.OnYandereStart(__instance, "Harmony.Start");
            }
            catch (Exception ex)
            {
                Plugin.Log?.LogError($"[YanderePatches] Postfix_Start error: {ex}");
            }
        }

        [HarmonyPostfix]
        [HarmonyPatch(nameof(YandereScript.ChangeSchoolwear))]
        private static void Postfix_ChangeSchoolwear(YandereScript __instance)
        {
            try
            {
                Plugin.EnsureControllerAlive("Harmony.ChangeSchoolwear");
                ClawdeenController.Instance?.OnYandereSchoolwearChanged(__instance);
            }
            catch (Exception ex)
            {
                Plugin.Log?.LogError($"[YanderePatches] Postfix_ChangeSchoolwear error: {ex}");
            }
        }

        [HarmonyPostfix]
        [HarmonyPatch(nameof(YandereScript.UpdateHair))]
        private static void Postfix_UpdateHair(YandereScript __instance)
        {
            try
            {
                Plugin.EnsureControllerAlive("Harmony.UpdateHair");
                ClawdeenController.Instance?.OnYandereHairUpdated(__instance);
            }
            catch (Exception ex)
            {
                Plugin.Log?.LogError($"[YanderePatches] Postfix_UpdateHair error: {ex}");
            }
        }

        [HarmonyPostfix]
        [HarmonyPatch(nameof(YandereScript.UpdateEyeColor))]
        private static void Postfix_UpdateEyeColor(YandereScript __instance)
        {
            try
            {
                Plugin.EnsureControllerAlive("Harmony.UpdateEyeColor");
                ClawdeenController.Instance?.OnYandereEyeColorUpdated(__instance);
            }
            catch (Exception ex)
            {
                Plugin.Log?.LogError($"[YanderePatches] Postfix_UpdateEyeColor error: {ex}");
            }
        }
    }
}
