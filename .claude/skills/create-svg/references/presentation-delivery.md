# Presentation, File Generation, Usage Guidelines & Deliverables (Phases 5–7)

## Phase 5: Presentation

Present logos in an organized, professional manner:

```markdown
# Logo Design Concepts

## Concept 1: [Concept Name/Theme]

### Design Rationale
[Explain the thinking behind this design, visual metaphors used, and how it represents the brand]

### Primary Logo (Horizontal)
```xml
<svg><!-- SVG code here --></svg>
```

**Usage:** Headers, website navigation, business cards
**Dimensions:** 200×60px (scalable)

### Vertical Layout
```xml
<svg><!-- SVG code here --></svg>
```

**Usage:** Social media profiles, mobile apps
**Dimensions:** 100×120px (scalable)

### Icon Only
```xml
<svg><!-- SVG code here --></svg>
```

**Usage:** Favicon, app icon, small spaces
**Dimensions:** 64×64px (scalable)

### Color Variations

**Full Color:**
- Primary: #4F46E5 (Indigo)
- Secondary: #10B981 (Emerald)

**Monochrome (Dark):**
- Single color: #1F2937 (Gray-900)

**Monochrome (Light):**
- Single color: #FFFFFF (White)

**Reversed:**
- For dark backgrounds

---

## Concept 2: [Concept Name/Theme]

[Repeat structure for additional concepts]
```

## Phase 6: File Generation

Save SVG files with proper naming:

```javascript
// File naming convention
company-name-logo-concept1-horizontal.svg
company-name-logo-concept1-vertical.svg
company-name-logo-concept1-icon.svg
company-name-logo-concept2-horizontal.svg
// etc.
```

Use the Write tool to save each variation:
```javascript
// Example
Write({
  file_path: "./logos/acme-logo-concept1-horizontal.svg",
  content: svgCode
});
```

## Phase 7: Usage Guidelines

Provide comprehensive usage documentation:

```markdown
# Logo Usage Guidelines

## File Formats Provided

### SVG (Scalable Vector Graphics)
- **Use for:** Websites, digital applications, large prints
- **Benefits:** Infinitely scalable, small file size, editable
- **How to use:** Embed directly in HTML or open in design tools

### Exporting to PNG
If you need PNG format:

**Option 1: Using Inkscape (Free)**
```bash
inkscape logo.svg --export-png=logo.png --export-width=1000
```

**Option 2: Using ImageMagick**
```bash
convert -background none logo.svg logo.png
```

**Option 3: Online Converter**
- Visit: https://cloudconvert.com/svg-to-png
- Upload SVG, download PNG

## Clear Space

Maintain minimum clear space around logo:
- Distance = Height of logo symbol
- No text or graphics in clear space

## Minimum Sizes

- **Digital:** 100px width minimum
- **Print:** 1 inch width minimum

## Color Usage

### Primary Color Palette
- Use full color on white/light backgrounds
- Use monochrome white on dark backgrounds
- Use monochrome dark on light backgrounds

### Color Variations by Context

**Website Headers:**
- Full color version preferred
- Ensure 4.5:1 contrast with background

**Social Media:**
- Use square/circular crops
- Provide background color if needed

**Print Materials:**
- Full color for color printing
- Monochrome black for B&W printing
- Consider spot color for cost-effective printing

## Incorrect Usage

❌ Do Not:
- Stretch or distort the logo
- Change colors outside approved palette
- Add effects (shadows, glows, etc.)
- Rotate or skew the logo
- Place on busy backgrounds without clear space
- Recreate or modify logo elements

## File Organization

```
logos/
  concept-1/
    horizontal/
      full-color.svg
      monochrome-dark.svg
      monochrome-light.svg
    vertical/
      [same variations]
    icon/
      [same variations]
  concept-2/
    [same structure]
```

## Technical Specifications

### Web Usage
```html
<!-- Inline SVG (Recommended for control) -->
<svg><!-- SVG code --></svg>

<!-- Image tag (Simpler) -->
<img src="logo.svg" alt="Company Name Logo" />

<!-- CSS Background -->
.logo {
  background-image: url('logo.svg');
  background-size: contain;
}
```

### Responsive Implementation
```css
.logo {
  width: 100%;
  max-width: 200px;
  height: auto;
}

/* Mobile */
@media (max-width: 768px) {
  .logo {
    max-width: 150px;
  }
}
```
```

## Deliverables

Provide complete logo package:

1. **SVG Files**
   - All concepts (3-5)
   - All layouts per concept (3-5)
   - All color variations (3-4)
   - Total: 30-75 files typically

2. **Documentation**
   - Usage guidelines
   - Color specifications
   - Size recommendations
   - Do's and don'ts

3. **Technical Info**
   - File organization structure
   - Export instructions (SVG to PNG)
   - Web implementation examples
   - Print specifications

4. **Optional: Mockups**
   - Logo on business card
   - Logo on website header
   - Logo on product
   - Logo on signage
