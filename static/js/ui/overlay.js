// Draws person boxes (US-5), face boxes with ages (US-6) and copy-move regions (US-2) on top of the preview image.

const PERSON_COLOR = () => getComputedStyle(document.documentElement).getPropertyValue("--person").trim();
const FACE_COLOR = () => getComputedStyle(document.documentElement).getPropertyValue("--face").trim();
const FORGERY_COLOR = () => getComputedStyle(document.documentElement).getPropertyValue("--forgery").trim();

export class Overlay {
    people = { person_boxes: [], faces: [] };
    forgery = { regions: [], lines: [] };
    show = { persons: true, faces: true, forgery: true };
    highlight = null;

    constructor(img, canvas) {
        this.img = img;
        this.canvas = canvas;
        new ResizeObserver(() => this.draw()).observe(img);
    }

    setData(people) {
        this.people = people || { person_boxes: [], faces: [] };
        this.highlight = null;
        this.draw();
    }

    setForgery(regions, lines) {
        this.forgery = { regions: regions || [], lines: lines || [] };
        this.draw();
    }

    toggle(layer, visible) {
        this.show[layer] = visible;
        this.draw();
    }

    setHighlight(faceIndex) {
        this.highlight = faceIndex;
        this.draw();
    }

    draw() {
        const { img, canvas } = this;
        if (!img.naturalWidth) return;
        const w = img.clientWidth;
        const h = img.clientHeight;
        const dpr = window.devicePixelRatio || 1;
        canvas.width = Math.round(w * dpr);
        canvas.height = Math.round(h * dpr);
        canvas.style.width = `${w}px`;
        canvas.style.height = `${h}px`;

        const ctx = canvas.getContext("2d");
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.clearRect(0, 0, w, h);
        const s = w / img.naturalWidth;

        if (this.show.forgery) this.#drawForgery(ctx, s);
        if (this.show.persons) {
            (this.people.person_boxes || []).forEach((det, i) => {
                this.#box(ctx, det.bbox, s, { color: PERSON_COLOR(), label: `Kişi ${i + 1}`, dash: [6, 4], width: 2 });
            });
        }
        if (this.show.faces) {
            (this.people.faces || []).forEach((face, i) => {
                const active = this.highlight === i;
                this.#box(ctx, face.face_bbox, s, {
                    color: FACE_COLOR(),
                    label: `~${face.age_estimate} yaş`,
                    dash: [],
                    width: active ? 4 : 2.5,
                    labelPos: "below",
                });
            });
        }
    }

    #drawForgery(ctx, s) {
        const color = FORGERY_COLOR();
        ctx.save();
        ctx.strokeStyle = color;
        ctx.globalAlpha = 0.55;
        ctx.lineWidth = 1;
        this.forgery.lines.forEach(([x1, y1, x2, y2]) => {
            ctx.beginPath();
            ctx.moveTo(x1 * s, y1 * s);
            ctx.lineTo(x2 * s, y2 * s);
            ctx.stroke();
        });
        ctx.restore();
        this.forgery.regions.forEach((g) => {
            // When the paste seam is not clear enough, the two regions are shown without claiming which is the copy.
            const known = g.direction_known !== false;
            this.#box(ctx, g.source_bbox, s, {
                color,
                label: known ? `Kaynak #${g.index}` : `Bölge #${g.index}-A`,
                dash: [5, 4],
                width: 2,
            });
            this.#box(ctx, g.target_bbox, s, {
                color,
                label: known ? `Kopya #${g.index}` : `Bölge #${g.index}-B`,
                dash: known ? [] : [5, 4],
                width: 2.5,
            });
        });
    }

    #box(ctx, bbox, s, { color, label, dash = [], width = 2, labelPos = "above" }) {
        const [x1, y1, x2, y2] = bbox.map((v) => v * s);
        ctx.save();
        ctx.strokeStyle = color;
        ctx.lineWidth = width;
        ctx.setLineDash(dash);
        ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
        ctx.setLineDash([]);

        ctx.font = "600 12px Inter, system-ui, sans-serif";
        const tw = ctx.measureText(label).width + 12;
        // Person labels sit above the box, face labels below it, so the two never overlap.
        let ly;
        if (labelPos === "below") {
            ly = y2 + 2;
        } else {
            ly = y1 > 22 ? y1 - 22 : y1 + 2;
        }
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.roundRect(x1, ly, tw, 20, 4);
        ctx.fill();
        ctx.fillStyle = "#111";
        ctx.fillText(label, x1 + 6, ly + 14);
        ctx.restore();
    }
}

/** Paint a face thumbnail cropped from the preview image into a small canvas. */
export function paintFaceThumb(canvas, img, bbox) {
    const size = 112;
    canvas.width = size;
    canvas.height = size;
    const [x1, y1, x2, y2] = bbox;
    const side = Math.max(x2 - x1, y2 - y1) * 1.2;
    const cx = (x1 + x2) / 2;
    const cy = (y1 + y2) / 2;
    canvas.getContext("2d").drawImage(img, cx - side / 2, cy - side / 2, side, side, 0, 0, size, size);
}
