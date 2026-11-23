"use client";

import { useEffect, useMemo, useRef } from "react";
import type { Label } from "@/lib/types";
import {
  WIZARD_EQUIPMENT_GROUPS,
  publicEquipmentImage,
  wizardEquipmentGroupSelected,
} from "@/lib/equipmentCatalog";
import { mediaUrl } from "@/lib/labels";
import { getMuscleTree, toggleMuscleIds, type MuscleTreeGroup } from "@/lib/muscleGroups";

function CheckRow({
  checked,
  indeterminate,
  onChange,
  children,
  indent,
}: {
  checked: boolean;
  indeterminate?: boolean;
  onChange: () => void;
  children: React.ReactNode;
  indent?: boolean;
}) {
  const ref = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (ref.current) ref.current.indeterminate = !!indeterminate;
  }, [indeterminate]);
  return (
    <label
      className={`flex cursor-pointer items-center gap-2.5 rounded-lg py-1.5 text-sm text-slate-600 transition select-none hover:bg-slate-50 ${
        indent ? "px-2 pl-8" : "px-2"
      }`}
    >
      <input
        ref={ref}
        type="checkbox"
        checked={checked}
        onChange={onChange}
        className="h-4 w-4 shrink-0 cursor-pointer accent-brand-500"
      />
      <span className={`min-w-0 flex-1 leading-snug ${checked || indeterminate ? "font-semibold text-slate-800" : ""}`}>
        {children}
      </span>
    </label>
  );
}

function MuscleGroupCheck({
  group,
  bySlug,
  muscleIds,
  onChangeMuscleIds,
}: {
  group: MuscleTreeGroup;
  bySlug: Map<string, Label>;
  muscleIds: number[];
  onChangeMuscleIds: (ids: number[]) => void;
}) {
  const childIds = group.slugs
    .map((slug) => bySlug.get(slug)?.id)
    .filter((id): id is number => typeof id === "number");
  if (!childIds.length) return null;
  const checked = childIds.every((id) => muscleIds.includes(id));

  return (
    <CheckRow checked={checked} onChange={() => onChangeMuscleIds(toggleMuscleIds(muscleIds, childIds))}>
      {group.label}
    </CheckRow>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="border-b border-slate-100 px-3 py-4 last:border-b-0">
      <p className="type-kicker mb-2 px-2 text-slate-400">{title}</p>
      {children}
    </div>
  );
}

interface Props {
  muscleGroups: Label[];
  muscleIds: number[];
  onChangeMuscleIds: (ids: number[]) => void;
  onResetMuscles: () => void;

  bodyweightOnly: boolean;
  equipSlugs: string[];
  onSelectAllEquipment: () => void;
  onToggleBodyweight: () => void;
  onToggleEquipment: (slug: string) => void;
}

export default function ExerciseFilterSidebar({
  muscleGroups,
  muscleIds,
  onChangeMuscleIds,
  onResetMuscles,
  bodyweightOnly,
  equipSlugs,
  onSelectAllEquipment,
  onToggleBodyweight,
  onToggleEquipment,
}: Props) {
  const allEquipment = !bodyweightOnly && equipSlugs.length === 0;
  const bySlug = useMemo(() => new Map(muscleGroups.map((m) => [m.key, m])), [muscleGroups]);
  const muscleTree = getMuscleTree();

  return (
    <aside className="rounded-2xl bg-white shadow-soft lg:self-start">
      <Section title="Dụng cụ">
        <CheckRow checked={allEquipment} onChange={onSelectAllEquipment}>
          Tất cả
        </CheckRow>
        <CheckRow checked={bodyweightOnly} onChange={onToggleBodyweight}>
          Không dụng cụ
        </CheckRow>
        {WIZARD_EQUIPMENT_GROUPS.map((group) => {
          const checked = wizardEquipmentGroupSelected(equipSlugs, group);
          const thumbSlug = group.products?.[0]?.slug || group.slugs[0];
          const src = mediaUrl(publicEquipmentImage(thumbSlug));
          return (
            <label
              key={group.id}
              className="flex cursor-pointer items-center gap-2.5 rounded-lg px-2 py-1.5 text-sm text-slate-600 transition select-none hover:bg-slate-50"
            >
              <input
                type="checkbox"
                checked={checked}
                onChange={() => onToggleEquipment(group.id)}
                className="h-4 w-4 shrink-0 cursor-pointer accent-brand-500"
              />
              {src ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={src} alt="" className="h-8 w-8 shrink-0 rounded-md bg-slate-50 object-contain" />
              ) : (
                <span className="h-8 w-8 shrink-0 rounded-md bg-slate-100" aria-hidden />
              )}
              <span className={`min-w-0 flex-1 leading-snug ${checked ? "font-semibold text-slate-800" : ""}`}>
                {group.label_vi}
              </span>
            </label>
          );
        })}
      </Section>

      <Section title="Nhóm cơ">
        <div className="space-y-1.5">
          <CheckRow checked={muscleIds.length === 0} onChange={onResetMuscles}>
            Tất cả nhóm cơ
          </CheckRow>
          {muscleTree.map((group) => (
            <MuscleGroupCheck
              key={group.key}
              group={group}
              bySlug={bySlug}
              muscleIds={muscleIds}
              onChangeMuscleIds={onChangeMuscleIds}
            />
          ))}
        </div>
      </Section>
    </aside>
  );
}
