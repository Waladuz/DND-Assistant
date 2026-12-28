import { Maximize, Minus, Plus } from "lucide-react";
import { Application, Container, Graphics, Sprite, Text, Texture } from "pixi.js";
import "pixi.js/unsafe-eval";
import { useEffect, useRef, useState } from "react";
import { type BattleMapView, type BattleToken } from "./api";
import { Alert } from "./ui";

type Point = { x: number; y: number };
type MoveToken = (token: BattleToken, point: Point) => Promise<boolean>;
export type FogMode = "reveal" | "cover";
type FogArea = { x0: number; y0: number; x1: number; y1: number; revealed: boolean };
type EditFog = (area: FogArea, revision: number) => void;
type FogDrag = { kind: "fog"; pointer: number; start: Point; mode: FogMode; revision: number; grid: BattleMapView["grid"] };
type Drag = FogDrag | { kind: "pan"; pointer: number; start: Point; offset: Point }
  | { kind: "token"; pointer: number; start: Point; offset: Point; token: BattleToken };
type Portrait = { texture?: Texture };
type RasterLayer = { sprite: Sprite; path?: string | null; image?: HTMLImageElement; texture?: Texture; error?: boolean };

function cellEdges(first: number, last: number, limit: number, cell: number, origin: number) {
  const start = origin + Math.floor((Math.min(first, last) - origin) / cell) * cell;
  const end = origin + (Math.floor((Math.max(first, last) - origin) / cell) + 1) * cell;
  return [Math.max(0, start), Math.min(limit, end)];
}

class MapViewport {
  private readonly world = new Container();
  private readonly background: RasterLayer = { sprite: new Sprite() };
  private readonly fog: RasterLayer = { sprite: new Sprite() };
  private readonly grid = new Graphics();
  private readonly tokens = new Container();
  private readonly fogSelection = new Graphics();
  private readonly markers = new Map<string, Container>();
  private readonly portraits = new Map<string, Portrait>();
  private readonly events = new AbortController();
  private readonly observer: ResizeObserver;
  private drag?: Drag;
  private autoFit = true;
  private disposed = false;
  private selected?: string;
  private actingTokens = new Set<string>();
  private targetIds: string[] | null = null;
  private fogMode: FogMode | null = null;
  private portraitRefresh?: number;

  constructor(
    private readonly app: Application, host: HTMLDivElement,
    private scene: BattleMapView, private readonly move: MoveToken, private readonly selectToken: (id: string) => void,
    private readonly editFog: EditFog, private readonly onRasterError: (error: boolean) => void,
  ) {
    this.world.addChild(this.background.sprite, this.fog.sprite, this.grid, this.tokens, this.fogSelection);
    app.stage.addChild(this.world);
    app.canvas.setAttribute("role", "img");
    app.canvas.setAttribute("aria-label", `Interaktive Karte ${scene.name}`);
    host.appendChild(app.canvas);
    this.observer = new ResizeObserver(() => {
      app.renderer.resize(Math.max(1, host.clientWidth), Math.max(1, host.clientHeight));
      if (this.autoFit) this.fit();
    });
    this.observer.observe(host);
    const { signal } = this.events;
    app.canvas.addEventListener("pointerdown", this.pointerDown, { signal });
    app.canvas.addEventListener("pointermove", this.pointerMove, { signal });
    app.canvas.addEventListener("pointerup", this.pointerUp, { signal });
    app.canvas.addEventListener("pointercancel", this.cancelDrag, { signal });
    app.canvas.addEventListener("lostpointercapture", this.cancelDrag, { signal });
    app.canvas.addEventListener("wheel", this.wheel, { passive: false, signal });
    this.sync(scene);
    this.fit();
  }

  private fitScale() {
    return Math.max(.02, Math.min(
      (this.app.screen.width - 32) / this.scene.width, (this.app.screen.height - 32) / this.scene.height,
    ));
  }

  fit() {
    this.autoFit = true;
    const scale = this.fitScale();
    this.world.scale.set(scale);
    this.world.position.set(
      (this.app.screen.width - this.scene.width * scale) / 2,
      (this.app.screen.height - this.scene.height * scale) / 2,
    );
  }

  zoom(multiplier: number, anchor = { x: this.app.screen.width / 2, y: this.app.screen.height / 2 }) {
    this.autoFit = false;
    const worldPoint = this.toWorld(anchor);
    const fit = this.fitScale();
    const scale = Math.max(fit * .45, Math.min(fit * 12, this.world.scale.x * multiplier));
    this.world.scale.set(scale);
    this.world.position.set(anchor.x - worldPoint.x * scale, anchor.y - worldPoint.y * scale);
  }

  sync(scene: BattleMapView, selected = this.selected, targetIds = this.targetIds, fogMode = this.fogMode) {
    if (this.disposed) return;
    if (this.drag?.kind === "fog" && this.fogMode !== fogMode) this.clearDrag();
    this.scene = scene;
    this.selected = selected;
    const acting = scene.initiative?.participants.find((entry) => entry.id === scene.initiative?.currentTurn);
    this.actingTokens = new Set(acting?.tokenIds);
    this.targetIds = targetIds;
    this.fogMode = fogMode;
    this.app.canvas.classList.toggle("map-targeting", Boolean(targetIds || fogMode));
    this.app.canvas.setAttribute("aria-label", `Interaktive Karte ${scene.name}`);
    this.loadRaster(this.background, scene.imagePath);
    this.loadRaster(this.fog, scene.fog.overlayPath ?? null);
    const grid = scene.grid;
    this.grid.clear();
    if (grid.visible) {
      for (let x = grid.originX; x < scene.width; x += grid.cellWidth) this.grid.moveTo(x, 0).lineTo(x, scene.height);
      for (let y = grid.originY; y < scene.height; y += grid.cellHeight) this.grid.moveTo(0, y).lineTo(scene.width, y);
      this.grid.stroke({ width: .9, color: 0xeadcaa, alpha: .55 });
    }
    const dragged = this.drag?.kind === "token" ? this.drag.token : undefined;
    const preview = dragged ? this.markers.get(dragged.id)?.position.clone() : undefined;
    this.clearMarkers();
    const activePaths = new Set(scene.tokens.map((token) => token.portraitPath));
    for (const [path, portrait] of this.portraits) {
      if (!activePaths.has(path)) {
        this.portraits.delete(path);
        portrait.texture?.destroy(true);
      }
    }
    for (const token of scene.tokens) {
      const marker = this.tokenMarker(token);
      marker.position.set(token.x, token.y);
      if (dragged?.id === token.id && preview) marker.position.copyFrom(preview);
      this.tokens.addChild(marker);
      this.markers.set(token.id, marker);
    }
  }

  private loadRaster(layer: RasterLayer, path: string | null) {
    if (layer.path === path) return;
    layer.path = path;
    // Hide the previous raster immediately when a more recent visibility state arrives.
    layer.sprite.visible = false;
    layer.sprite.texture = Texture.EMPTY;
    layer.texture?.destroy(true);
    layer.texture = undefined;
    layer.image = undefined;
    layer.error = false;
    this.onRasterError(Boolean(this.background.error || this.fog.error));
    if (path === null) return;

    const image = new Image();
    layer.image = image;
    image.src = `/api/v1${path}`;
    void image.decode().then(() => {
      if (this.disposed || layer.image !== image) return;
      layer.texture = Texture.from(image, true);
      layer.sprite.texture = layer.texture;
      layer.sprite.visible = true;
    }).catch(() => {
      if (this.disposed || layer.image !== image) return;
      layer.error = true;
      this.onRasterError(true);
    });
  }

  private markerRadius(portrait: boolean) {
    return Math.max(3, Math.min(this.scene.grid.cellWidth, this.scene.grid.cellHeight) * (portrait ? .43 : .38));
  }

  private tokenMarker(token: BattleToken) {
    const marker = new Container();
    const texture = token.portraitPath ? this.loadPortrait(token.portraitPath) : undefined;
    const radius = this.markerRadius(Boolean(texture));
    const fill = token.kind === "monster" ? 0x713a2e : 0x263e39;
    const target = this.targetIds?.includes(token.id);
    const acting = this.actingTokens.has(token.id);
    const outline = {
      width: Math.max(1, radius * (target || acting ? .19 : .11)),
      color: target ? 0xf6a37a : acting ? 0xffd47c : this.selected === token.id ? 0xffffff : 0xe6cda1,
    };
    marker.alpha = token.defeated || !token.active ? .46 : this.targetIds && !target && this.selected !== token.id ? .65 : 1;
    if (texture) {
      const size = radius * 2;
      const sprite = new Sprite(texture);
      sprite.anchor.set(.5);
      sprite.width = sprite.height = size;
      marker.addChild(new Graphics().rect(-radius, -radius, size, size).fill(fill), sprite,
        new Graphics().rect(-radius, -radius, size, size).stroke(outline));
      return marker;
    }
    const initials = token.name.split(/\s+/).slice(0, 2).map((part) => Array.from(part)[0] ?? "").join("").toUpperCase();
    const text = new Text({ text: initials, style: { fill: 0xfff4dd, fontSize: Math.max(4, radius * .91), fontWeight: "bold" } });
    text.anchor.set(.5);
    marker.addChild(new Graphics().circle(0, 0, radius).fill(fill).stroke(outline), text);
    return marker;
  }

  private loadPortrait(path: string) {
    const cached = this.portraits.get(path);
    if (cached) return cached.texture;
    const portrait: Portrait = {};
    this.portraits.set(path, portrait);
    const image = new Image();
    image.src = `/api/v1${path}`;
    void image.decode().then(() => {
      if (this.portraits.get(path) !== portrait) return;
      portrait.texture = Texture.from(image, true);
      this.portraitRefresh ??= requestAnimationFrame(() => {
        this.portraitRefresh = undefined;
        this.sync(this.scene);
      });
    }).catch(() => undefined);
  }

  private clearMarkers() {
    this.tokens.removeChildren().forEach((item) => item.destroy({ children: true }));
    this.markers.clear();
  }

  private screenPoint(event: MouseEvent): Point {
    const rect = this.app.canvas.getBoundingClientRect();
    return { x: (event.clientX - rect.left) * this.app.screen.width / rect.width,
             y: (event.clientY - rect.top) * this.app.screen.height / rect.height };
  }

  private toWorld(point: Point): Point {
    return { x: (point.x - this.world.x) / this.world.scale.x, y: (point.y - this.world.y) / this.world.scale.y };
  }

  private bound(point: Point): Point {
    return { x: Math.max(0, Math.min(this.scene.width - 1, Math.round(point.x))),
             y: Math.max(0, Math.min(this.scene.height - 1, Math.round(point.y))) };
  }

  private pointerDown = (event: PointerEvent) => {
    const pan = event.button === 1 || (event.button === 0 && event.altKey);
    if ((!pan && event.button !== 0) || this.drag) return;
    const start = this.screenPoint(event);
    const world = this.toWorld(start);
    if (!pan && this.fogMode) {
      if (world.x < 0 || world.y < 0 || world.x >= this.scene.width || world.y >= this.scene.height) return;
      this.drag = { kind: "fog", pointer: event.pointerId, start: this.fogPoint(start), mode: this.fogMode,
        revision: this.scene.revision, grid: this.scene.grid };
      this.drawFogSelection(this.drag, this.drag.start);
      this.app.canvas.setPointerCapture(event.pointerId);
      return;
    }
    if (pan) event.preventDefault();
    const token = pan ? undefined : [...this.scene.tokens].reverse().find((item) => {
      if (this.targetIds && !this.targetIds.includes(item.id)) return false;
      const x = item.x - world.x;
      const y = item.y - world.y;
      const hasPortrait = Boolean(item.portraitPath && this.portraits.get(item.portraitPath)?.texture);
      const distance = hasPortrait ? Math.max(Math.abs(x), Math.abs(y)) : Math.hypot(x, y);
      return distance <= this.markerRadius(hasPortrait);
    });
    if (token) {
      this.selectToken(token.id);
      if (this.targetIds) return;
    }
    this.drag = token?.canMove
      ? { kind: "token", pointer: event.pointerId, start, token, offset: { x: token.x - world.x, y: token.y - world.y } }
      : { kind: "pan", pointer: event.pointerId, start, offset: { x: this.world.x, y: this.world.y } };
    this.app.canvas.setPointerCapture(event.pointerId);
    this.app.canvas.classList.add("map-dragging");
  };

  private pointerMove = (event: PointerEvent) => {
    const drag = this.drag;
    if (!drag || drag.pointer !== event.pointerId) return;
    const point = this.screenPoint(event);
    if (drag.kind === "fog") {
      this.drawFogSelection(drag, this.fogPoint(point));
    } else if (drag.kind === "token") {
      const target = this.target(point, drag.offset);
      this.markers.get(drag.token.id)?.position.set(target.x, target.y);
    } else {
      this.autoFit = false;
      this.world.position.set(drag.offset.x + point.x - drag.start.x, drag.offset.y + point.y - drag.start.y);
    }
  };

  private target(point: Point, offset: Point): Point {
    const world = this.toWorld(point);
    return this.bound({ x: world.x + offset.x, y: world.y + offset.y });
  }

  private fogPoint(point: Point): Point {
    const world = this.toWorld(point);
    return this.bound({ x: Math.floor(world.x), y: Math.floor(world.y) });
  }

  private drawFogSelection(drag: FogDrag, end: Point) {
    const { grid, start } = drag;
    const [left, right] = cellEdges(start.x, end.x, this.scene.width, grid.cellWidth, grid.originX);
    const [top, bottom] = cellEdges(start.y, end.y, this.scene.height, grid.cellHeight, grid.originY);
    const color = drag.mode === "reveal" ? 0x91d5ad : 0xeaa185;
    this.fogSelection.clear().rect(left, top, right - left, bottom - top)
      .fill({ color, alpha: .28 }).stroke({ color, width: 2 / this.world.scale.x });
  }

  private pointerUp = (event: PointerEvent) => {
    const drag = this.drag;
    if (!drag || drag.pointer !== event.pointerId) return;
    const end = this.screenPoint(event);
    this.clearDrag();
    if (drag.kind === "fog") {
      const { x, y } = this.fogPoint(end);
      this.editFog({ x0: drag.start.x, y0: drag.start.y, x1: x, y1: y, revealed: drag.mode === "reveal" }, drag.revision);
    } else if (drag.kind === "token" && Math.hypot(end.x - drag.start.x, end.y - drag.start.y) >= 3) {
      void this.move(drag.token, this.target(end, drag.offset)).finally(() => this.sync(this.scene));
    } else {
      this.sync(this.scene);
    }
  };

  private cancelDrag = (event: PointerEvent) => {
    if (this.drag?.pointer === event.pointerId) {
      this.clearDrag();
      this.sync(this.scene);
    }
  };

  private clearDrag() {
    this.drag = undefined;
    this.fogSelection.clear();
    this.app.canvas.classList.remove("map-dragging");
  }

  private wheel = (event: WheelEvent) => {
    event.preventDefault();
    this.zoom(event.deltaY < 0 ? 1.18 : 1 / 1.18, this.screenPoint(event));
  };

  destroy() {
    this.disposed = true;
    this.events.abort();
    this.observer.disconnect();
    if (this.portraitRefresh !== undefined) cancelAnimationFrame(this.portraitRefresh);
    this.clearMarkers();
    for (const portrait of this.portraits.values()) portrait.texture?.destroy(true);
    this.portraits.clear();
    this.background.texture?.destroy(true);
    this.fog.texture?.destroy(true);
    this.app.destroy({ removeView: true }, { children: true });
  }
}

export default function MapCanvas({ scene, selected, onMove, onSelect, targetIds, fogMode, onEditFog }: {
  scene: BattleMapView; selected: string; onMove: MoveToken; onSelect: (id: string) => void; targetIds?: string[];
  fogMode: FogMode | null; onEditFog: EditFog;
}) {
  const host = useRef<HTMLDivElement>(null);
  const viewport = useRef<MapViewport | undefined>(undefined);
  const current = useRef({ scene, selected, onMove, onSelect, targetIds, fogMode, onEditFog });
  const [ready, setReady] = useState(false);
  const [error, setError] = useState(false);
  current.current = { scene, selected, onMove, onSelect, targetIds, fogMode, onEditFog };

  useEffect(() => {
    const element = host.current!;
    let active = true;
    const app = new Application();
    setReady(false);
    setError(false);
    const start = async () => {
      await app.init({
        width: Math.max(1, element.clientWidth), height: Math.max(1, element.clientHeight),
        background: 0x161b18, resolution: Math.min(2, window.devicePixelRatio || 1), autoDensity: true,
        preference: ["webgl", "canvas"],
      });
      if (!active) {
        app.destroy({ removeView: true }, { children: true });
        return;
      }
      viewport.current = new MapViewport(app, element, current.current.scene,
        (token, point) => current.current.onMove(token, point), (id) => current.current.onSelect(id),
        (area, revision) => current.current.onEditFog(area, revision), setError);
      viewport.current.sync(current.current.scene, current.current.selected, current.current.targetIds ?? null,
        current.current.fogMode);
      setReady(true);
    };
    void start().catch(() => { if (active) setError(true); });
    return () => {
      active = false;
      viewport.current?.destroy();
      viewport.current = undefined;
    };
  }, [scene.id]);
  useEffect(() => viewport.current?.sync(scene, selected, targetIds ?? null, fogMode), [scene, selected, targetIds, fogMode]);

  return <section className="map-viewer" aria-label="Kartenansicht">
    <div className="map-toolbar">
      <button type="button" className="button secondary" disabled={!ready} aria-label="Karte verkleinern"
        onClick={() => viewport.current?.zoom(1 / 1.25)}><Minus size={19} /></button>
      <button type="button" className="button secondary" disabled={!ready} aria-label="Karte vergrößern"
        onClick={() => viewport.current?.zoom(1.25)}><Plus size={19} /></button>
      <button type="button" className="button secondary" disabled={!ready} aria-label="Ganze Karte anzeigen"
        onClick={() => viewport.current?.fit()}><Maximize size={18} /></button>
    </div>
    {error && <Alert>Die Karte konnte im Browser nicht gerendert werden.</Alert>}
    <div className="map-canvas" ref={host} />
  </section>;
}
