# Conky Konfigurációk

## Rendszerinformációk

```
Conky - a lightweight system monitor
conky.config = {
    alignment = 'top_right',
    gap_x = 10,
    gap_y = 10,
    background = false,
    update_interval = 1.0,
    double_buffer = true,
    text_buffer_size = 2048,
    use_xft = true,
    font = 'Arial:size=10',
};

conky.text = [[
${color grey}Rendszer: ${color red}${nodename}${color}
${color grey}Kernel: ${color green}${kernel}${color}
${color grey}Feltöltési idő: ${color green}${uptime}${color}

${color grey}CPU: ${color red}${cpu}% ${alignr}${cpubar 6,60}
${color grey}RAM: ${color red}$memperc% ${alignr}${membar 6,60}

${color grey}Processzorok:
${color red}${top name 1}${alignr}${top pid 1}
${top name 2}${alignr}${top pid 2}
${top name 3}${alignr}${top pid 3}
]];
            
```

## Digitális Óra és Naptár

```
# Minimalista óra és dátum
conky.config = {
    alignment = 'top_left',
    gap_x = 20,
    gap_y = 20,
    background = false,
    update_interval = 1.0,
    use_xft = true,
    font = 'Sans-Serif:size=14:bold',
    draw_shades = false,
    draw_outline = false,
    draw_borders = false,
};

conky.text = [[
${color #1d4ed8}${font Sans-Serif:size=40:bold}${time %H:%M}${font}${color}
${color #6b7280}${font Sans-Serif:size=12}${time %A, %Y. %B %d.}${font}${color}
]];
            
```

## Hálózati Statisztika

```
# Hálózati sebességfigyelő
conky.config = {
    alignment = 'bottom_right',
    gap_x = 10,
    gap_y = 10,
    background = false,
    update_interval = 2.0,
    double_buffer = true,
    draw_shades = false,
    draw_outline = false,
    draw_borders = false,
};

conky.text = [[
${color grey}Hálózat (${addr eth0}):
${color red}Feltöltés: ${color green}${upspeed eth0}/s
${color red}Letöltés: ${color green}${downspeed eth0}/s
${color grey}Összes feltöltés: ${color green}${totalup eth0}
${color grey}Összes letöltés: ${color green}${totaldown eth0}
]];
            
```
