<script setup>
import { Braces, CalendarDays, FileText, Megaphone, Trophy, GraduationCap, Link2 } from "@lucide/vue";
import { useCompetitionZoneNav } from "../composables/useCompetitionZoneNav";

defineProps({ active: String });
const { competitionZoneNav } = useCompetitionZoneNav();
const icons = { calendar: CalendarDays, tricks: Braces, schedule: Trophy, notice: Megaphone, practice: Link2 };
</script>

<template>
  <nav class="competition-tabs" aria-label="赛事专区">
    <RouterLink v-for="section in competitionZoneNav" :key="section.key"
      :to="{ name: 'competitions', query: { tab: section.key } }"
      :aria-current="active === section.key ? 'page' : undefined">
      <component :is="icons[section.builtin_view] || FileText" :size="16" />
      {{ section.title }}
    </RouterLink>
    <RouterLink :to="{ name: 'school-surveys' }"><GraduationCap :size="17" />高校调研</RouterLink>
  </nav>
</template>

<style scoped>
.competition-tabs {display:flex;flex-wrap:wrap;align-items:center;gap:4px clamp(12px,2.2vw,32px);border-bottom:1px solid var(--ui-border);}
a {display:flex;align-items:center;gap:7px;padding:10px 2px 16px;color:var(--ui-text-muted);font-weight:500;font-size:14px;}
a:hover,a[aria-current] {color:var(--ui-primary-text);}
a[aria-current] {box-shadow:inset 0 -2px var(--ui-primary);}
@media(max-width:820px){
  .competition-tabs {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:4px;padding:4px;border:0;border-radius:12px;background:var(--ui-bg-muted);}
  a {padding:10px 2px;justify-content:center;font-size:13px;gap:5px;border-radius:8px;text-align:center;}
  a[aria-current] {box-shadow:var(--shadow-sm);background:var(--ui-bg);}
  svg {flex:none;}
}
@media(max-width:370px){svg {display:none;}}
</style>
