import torch
from torch.utils.data import Dataset
from PIL import Image
import os

class PokemonDataset(Dataset):
  def __init__(self, labels_dataframe, image_dir, type_names, transform=None):
    self.labels_dataframe = labels_dataframe
    self.image_dir = image_dir
    self.type_to_index = {type_name: type_index for type_index, type_name in enumerate(type_names)}
    self.transform = transform
  
  def __len__(self):
    return len(self.labels_dataframe)

  def __getitem__(self, index):
    pokemon_label_row = self.labels_dataframe.iloc[index]

    # 画像データ（3チャネルへの変換込）
    image_path = os.path.join(self.image_dir, f"{pokemon_label_row['id']}.png")
    rgba_image = Image.open(image_path)
    rgba_image = rgba_image.convert("RGBA")
    image = Image.new("RGB", rgba_image.size, (255, 255, 255))
    image.paste(rgba_image, mask=rgba_image.getchannel("A"))
    if self.transform is not None:
      image = self.transform(image)

    # ラベルデータ（multi-hot形式へ変換）
    label = torch.zeros(len(self.type_to_index), dtype=torch.float32)
    label[self.type_to_index[pokemon_label_row["type1"]]] = 1.0
    if pokemon_label_row["type2"] != "": # 単タイプのポケモンであれば、if文内に入らない
      label[self.type_to_index[pokemon_label_row["type2"]]] = 1.0

    return image, label
