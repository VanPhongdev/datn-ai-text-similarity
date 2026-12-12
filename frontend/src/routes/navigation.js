import { Activity, BarChart3, ClipboardList, FilePlus2, FolderOpen, History, House, Shield, UserRound } from 'lucide-react';

export const userPages = [
  ['/trang-chu', 'Trang chủ', House],
  ['/kiem-tra-moi', 'Kiểm tra mới', FilePlus2],
  ['/ket-qua', 'Kết quả', BarChart3],
  ['/lich-su', 'Lịch sử', History],
  ['/bao-cao', 'Báo cáo', ClipboardList],
];
export const adminPages = [
  ['/quan-tri', 'Tổng quan quản trị', Shield],
  ['/quan-ly-kho', 'Quản lý kho', FolderOpen],
  ['/phuong-phap-danh-gia', 'Phương pháp và đánh giá', Activity],
  ['/tai-khoan', 'Hồ sơ quản trị', UserRound],
];

