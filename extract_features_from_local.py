#!/usr/bin/env python3
"""
Extract image features from downloaded product images.

This script uses ResNet50 to extract features from product images
and saves them for similarity matching.

Usage:
    python extract_features_from_local.py
    python extract_features_from_local.py --retailer boonthavorn
"""

import json
import numpy as np
import pickle
import argparse
from pathlib import Path
from tqdm.auto import tqdm
import torch
from torchvision import models, transforms
from PIL import Image

def extract_features_from_file(image_path):
    """Extract features from local image file"""
    try:
        img = Image.open(image_path).convert('RGB')
        img_tensor = transform(img).unsqueeze(0).to(device)
        with torch.no_grad():
            features = model(img_tensor)
        return features.cpu().numpy().flatten()
    except Exception as e:
        return None

def extract_product_features(image_paths):
    """Get averaged features from multiple product images"""
    if not image_paths:
        return None
    
    features_list = []
    for path in image_paths:
        feat = extract_features_from_file(path)
        if feat is not None:
            features_list.append(feat)
    
    if not features_list:
        return None
    
    return np.mean(features_list, axis=0)


def process_retailer(retailer, images_dir, mapping_dir, output_dir, model, device):
    """Extract features for a single retailer"""
    
    retailer_lower = retailer.lower()
    mapping_file = mapping_dir / f"{retailer_lower}_image_paths.json"
    
    if not mapping_file.exists():
        print(f"   ⚠️  Mapping file not found: {mapping_file}")
        return False
    
    # Load image path mappings
    with open(mapping_file, 'r', encoding='utf-8') as f:
        image_map = json.load(f)
    
    print(f"\n📦 Processing {retailer}:")
    print(f"   📄 Found {len(image_map):,} products with images")
    
    # Create output directory
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"{retailer_lower}_image_features.pkl"
    
    print(f"   📂 Output file: {output_file}")
    print(f"   📂 File exists: {output_file.exists()}")
    
    # Load existing features if available
    existing_features = {}
    if output_file.exists():
        try:
            with open(output_file, 'rb') as f:
                existing_features = pickle.load(f)
            print(f"   📊 Loaded {len(existing_features):,} existing features")
        except Exception as e:
            print(f"   ⚠️  Could not load existing features: {e}")
            existing_features = {}
    else:
        print(f"   ℹ️  No existing features file found")
    
    # Extract features
    features = existing_features.copy()
    failed = 0
    skipped = 0
    extracted = 0
    
    for sku, image_paths in tqdm(image_map.items(), desc=f"{retailer} features"):
        # Skip if already extracted
        if sku in existing_features:
            skipped += 1
            continue
        
        feat = extract_product_features(image_paths)
        if feat is not None:
            features[sku] = feat
            extracted += 1
        else:
            failed += 1
    
    # Save features
    with open(output_file, 'wb') as f:
        pickle.dump(features, f)
    
    print(f"   ✅ Extracted: {extracted:,} new features")
    if skipped > 0:
        print(f"   ⏭️  Skipped: {skipped:,} (already extracted)")
    if failed > 0:
        print(f"   ⚠️  Failed: {failed:,}")
    print(f"   💾 Total features: {len(features):,}")
    print(f"   💾 Saved: {output_file.name}")
    
    return True


def main():
    parser = argparse.ArgumentParser(
        description='Extract image features from downloaded product images'
    )
    parser.add_argument(
        '--retailer',
        type=str,
        help='Process only specific retailer (e.g., boonthavorn)'
    )
    parser.add_argument(
        '--images-dir',
        type=Path,
        default=Path('downloaded_images'),
        help='Directory containing downloaded images (default: downloaded_images)'
    )
    parser.add_argument(
        '--mapping-dir',
        type=Path,
        default=Path('image_mappings'),
        help='Directory containing image path mappings (default: image_mappings)'
    )
    parser.add_argument(
        '--output-dir',
        type=Path,
        default=Path('extracted_features'),
        help='Output directory for features (default: extracted_features)'
    )
    
    args = parser.parse_args()
    
    images_dir = args.images_dir
    mapping_dir = args.mapping_dir
    output_dir = args.output_dir
    
    if not mapping_dir.exists():
        print(f"❌ Mapping directory not found: {mapping_dir}")
        return
    
    print("="*80)
    print("🎨 Extract Image Features")
    print("="*80)
    print(f"📁 Images directory: {images_dir}")
    print(f"📁 Mapping directory: {mapping_dir}")
    print(f"📁 Output directory: {output_dir}")
    
    # Load ResNet50 model
    print("\n📦 Loading ResNet50 model...")
    model = models.resnet50(pretrained=True)
    model = torch.nn.Sequential(*list(model.children())[:-1])
    model.eval()
    
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    model = model.to(device)
    print(f"✅ Model loaded on {device}")
    
    # Find retailers to process
    if args.retailer:
        retailers = [args.retailer]
    else:
        # Find all mapping files
        mapping_files = list(mapping_dir.glob("*_image_paths.json"))
        retailers = [f.stem.replace('_image_paths', '') for f in mapping_files]
    
    if not retailers:
        print("\n⚠️  No retailers found")
        return
    
    print(f"📦 Found {len(retailers)} retailer(s): {', '.join(retailers)}")
    
    # Define transform
    global transform
    transform = transforms.Compose([
        transforms.Resize(256),
        transforms.CenterCrop(224),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])
    
    # Process each retailer
    success_count = 0
    for retailer in retailers:
        if process_retailer(retailer, images_dir, mapping_dir, output_dir, model, device):
            success_count += 1
    
    print("\n" + "="*80)
    print(f"🎉 Done! Processed {success_count}/{len(retailers)} retailer(s)")
    print(f"📁 Features: {output_dir}")
    print("="*80)


if __name__ == '__main__':
    main()
