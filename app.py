import os

def check_yolo_annotation(file_path):
    """
    YOLO Annotation ဖိုင်တစ်ခုချင်းစီကို စစ်ဆေးပြီး အမှားတွေ့ရင် Flag ပြန်ပေးမယ့် Function
    """
    errors = []
    corrected_lines = []
    has_error = False

    if not os.path.exists(file_path):
        return False, ["File not found"], []

    with open(file_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    for line_no, line in enumerate(lines, 1):
        parts = line.strip().split()
        if not parts:
            continue
        
        # YOLO format တွင် တန်ဖိုး ၅ ခု ရှိရမည် (class_id, x_center, y_center, width, height)
        if len(parts) != 5:
            errors.append(f"Line {line_no}: Invalid format (Must have 5 values)")
            has_error = True
            continue

        try:
            class_id = int(parts[0])
            coords = [float(x) for x in parts[1:]]
            
            # Coordinate တန်ဖိုးများသည် 0 နှင့် 1 ကြားတွင်သာ ရှိရမည်
            out_of_bounds = any(c < 0.0 or c > 1.0 for c in coords)
            # Width သို့မဟုတ် Height က 0 ဖြစ်နေပါက အမှားအဖြစ် သတ်မှတ်မည်
            invalid_size = coords[2] <= 0 or coords[3] <= 0

            if out_of_bounds or invalid_size:
                errors.append(f"Line {line_no}: Out of bounds or invalid box size {coords}")
                has_error = True
            else:
                corrected_lines.append(line)
        except ValueError:
            errors.append(f"Line {line_no}: Contains invalid numeric values")
            has_error = True

    return has_error, errors, corrected_lines

def clean_dataset(labels_dir, output_dir):
    """
    Folder တစ်ခုလုံးရှိ Annotation ဖိုင်များကို စစ်ဆေးပြီး သန့်ရှင်းသော Dataset ကို သီးသန့်ထုတ်ပေးမည့် Function
    """
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    report = {"total": 0, "clean": 0, "corrupted": 0, "details": {}}

    for file_name in os.listdir(labels_dir):
        if file_name.endswith('.txt') and file_name != 'classes.txt':
            report["total"] += 1
            file_path = os.path.join(labels_dir, file_name)
            
            has_error, errors, corrected_lines = check_yolo_annotation(file_path)
            
            if has_error:
                report["corrupted"] += 1
                report["details"][file_name] = errors
                # အမှားများကို ဖယ်ထုတ်ပြီးသား ဖိုင်ကို Output folder ထဲသို့ သိမ်းမည်
                if corrected_lines:
                    out_path = os.path.join(output_dir, file_name)
                    with open(out_path, 'w', encoding='utf-8') as out_f:
                        out_f.writelines(corrected_lines)
            else:
                report["clean"] += 1
                # ပြဿနာမရှိသောဖိုင်ကို တိုက်ရိုက်ကူးယူသိမ်းဆည်းမည်
                out_path = os.path.join(output_dir, file_name)
                with open(out_path, 'w', encoding='utf-8') as out_f:
                    out_f.writelines(corrected_lines)

    return report