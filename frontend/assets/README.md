# Images de l'interface

- `logo.svg` : logo AutoMaint AI (original, libre d'utilisation dans le projet).
- **Image de fond** : dépose ici un fichier nommé `background.jpg`, `background.png`
  ou `background.webp`. Il sera utilisé automatiquement en fond d'écran, assombri
  pour garder le texte lisible. Sans fichier, un dégradé est affiché.

Utilise uniquement des images dont tu as les droits (tes propres photos, ou des
images sous licence libre, ex. Wikimedia Commons, Unsplash, Pexels, en respectant
la licence et en citant l'auteur si demandé).

## Photos des véhicules (`cars/`)

Une photo par génération du catalogue, affichée quand on sélectionne le modèle.
Elles proviennent de Wikimedia Commons (image principale de l'article Wikipédia
de la génération) et sont téléchargées par `python scripts/fetch_car_images.py`,
qui ne garde que les licences libres (CC BY, CC BY-SA, CC0, domaine public).
L'auteur, la licence et le lien vers la source de chaque photo sont enregistrés
dans `cars/cars.json` et affichés sous l'image dans l'interface.
Une génération sans photo libre affiche une silhouette.
