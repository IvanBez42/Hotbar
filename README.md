<div align="center">
  <img alt="" src="data/icons/io.github.IvanBez42.Hotbar.svg" width="128" height="128">
  <h1>Hotbar</h1>
</div>

[![Latest release](https://img.shields.io/github/v/release/IvanBez42/Hotbar)](https://github.com/IvanBez42/Hotbar/releases/latest)
[![Open milestones](https://img.shields.io/github/milestones/open/IvanBez42/Hotbar)](https://github.com/IvanBez42/Hotbar/milestones)
[![Security Rating](https://sonarcloud.io/api/project_badges/measure?project=IvanBez42_Hotbar&metric=security_rating)](https://sonarcloud.io/summary/new_code?id=IvanBez42_Hotbar)
[![Reliability Rating](https://sonarcloud.io/api/project_badges/measure?project=IvanBez42_Hotbar&metric=reliability_rating)](https://sonarcloud.io/summary/new_code?id=IvanBez42_Hotbar)
[![Lines of Code](https://sonarcloud.io/api/project_badges/measure?project=IvanBez42_Hotbar&metric=ncloc)](https://sonarcloud.io/summary/new_code?id=IvanBez42_Hotbar)

![Hotbar showing a library of games](data/screenshots/MainUI.png)

Hotbar is a minimalistic Adwaita game launcher that brings all of your games together in one place. Games are imported automatically from:

- Steam
- Games installed as desktop apps
- Heroic, including Epic, GOG and Amazon games
- Epic Games Launcher
- Lutris
- Legendary
- itch

You can also add your own games, hide the ones you don't want to see, and look any game up on sites like ProtonDB, PCGamingWiki and HowLongToBeat.

<details>
  <summary>More screenshots</summary>

![Games filtered by source in the sidebar](data/screenshots/Library.png)
![Editing a game's details](data/screenshots/GameEdit.png)
![Resetting a game's details](data/screenshots/Reset.png)

</details>

## Install

```sh
flatpak install --user https://ivanbez42.github.io/Hotbar/io.github.IvanBez42.Hotbar.flatpakref
```

Updates arrive through your software store or `flatpak update`.

## Acknowledgements

Hotbar is a fork of [Cartridges](https://codeberg.org/kramo/cartridges) by kramo, licensed under [GPL-3.0-or-later](LICENSE).
The Steam source uses code from Solstice Game Studios’ [fork](https://github.com/solsticegamestudios/vdf) of vdf, licensed under [MIT](https://github.com/solsticegamestudios/vdf/blob/be1f7220238022f8b29fe747f0b643f280bfdb6e/LICENSE).
