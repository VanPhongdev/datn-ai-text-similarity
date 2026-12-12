import { FileText, Split, GitMerge, ListChecks, Scale, ScanText } from 'lucide-react';
import { Panel } from '../components/ui';

const pipeline = [
  [FileText, 'Văn bản đầu vào', 'Nhập trực tiếp hoặc trích xuất từ TXT, DOCX.'],
  [ScanText, 'Chuẩn hóa và tách câu', 'Chuẩn hóa NFC, khoảng trắng và giữ vị trí câu trong văn bản đã chuẩn hóa.'],
  [Split, 'Đối chiếu từng câu', 'So từng câu với các đoạn tham chiếu đang dùng.'],
  [GitMerge, 'Kết hợp Hybrid', 'Ghép theo cùng đoạn nguồn, xếp theo điểm giảm dần và giữ tối đa 5 kết quả.'],
  [Scale, 'Đánh dấu câu', 'So điểm Hybrid lớn nhất của câu với ngưỡng đánh dấu.'],
  [ListChecks, 'Tổng hợp', 'Tính tỷ lệ theo độ dài và tổng hợp các nguồn liên quan.'],
];

const formulas = [
  ['TF-IDF', 'Đặc trưng từ vựng', 'w(t,d) = tf(t,d) × [1 + ln((1 + N) / (1 + df(t)))]',
    'tf là số lần từ t xuất hiện trong văn bản d. N là số đoạn tham chiếu hợp lệ, df là số đoạn chứa t. Sau khi tách từ bằng Underthesea, hệ thống dùng chữ thường, làm trơn IDF và chuẩn hóa L2. Trọng số không âm.'],
  ['Cosine similarity', 'So sánh hướng của hai vector', 'cos(x,y) = (x · y) / (‖x‖₂ × ‖y‖₂)',
    'Với hai vector khác 0, cosine nằm trong [−1, 1]. Vector TF-IDF không âm nên điểm từ vựng L nằm trong [0, 1]. Nếu câu không có từ trong từ điển, điểm từ vựng bằng 0.'],
  ['Sentence-BERT', 'Đối chiếu ngữ nghĩa', 'S = max(0, C)',
    'Mô hình paraphrase-multilingual-MiniLM-L12-v2 mã hóa trực tiếp văn bản chuẩn hóa thành vector L2 có 384 chiều. Tích vô hướng được giới hạn trong [−1, 1] để lưu cosine gốc C. Điểm S dùng cho Hybrid nằm trong [0, 1].'],
  ['Hybrid', 'Kết hợp hai điểm cùng nguồn', 'H = α × L + (1 − α) × S',
    'α là trọng số từ vựng trong [0, 1], mặc định 0,50. Mỗi cặp câu và đoạn nhận một điểm H trong [0, 1]. Khi α bằng 0, chỉ điểm ngữ nghĩa sau cắt được dùng.'],
  ['Ngưỡng đánh dấu', 'Chọn câu cần xem lại', 'maxᵣ H(c, r) ≥ τ',
    'c là câu đang xét, r là đoạn nguồn. Ngưỡng τ thuộc [0, 1], mặc định 0,50. Điểm bằng ngưỡng vẫn được đánh dấu. Các mốc khảo sát ở tab kế tiếp không thay đổi cấu hình này.'],
  ['Tỷ lệ theo độ dài', 'Tổng hợp trên văn bản', 'R = 100% × Σ độ dài câu đánh dấu / Σ độ dài mọi câu',
    'Độ dài tính theo token Underthesea, có thể gồm dấu câu. Nếu thiếu token, dùng số phần tách bằng khoảng trắng và tối thiểu một đơn vị mỗi câu. R từ 0 đến 100%, khác với số câu được đánh dấu. Dưới 20% là thấp, từ 20% đến dưới 50% là trung bình, từ 50% là cao.'],
];

export function MethodologyOverview() {
  return <>
    <Panel title="Quy trình đối chiếu">
      <ol className="sci-flow">{pipeline.map(([Icon, title, detail], i) => <li key={title}>
        <div><span><Icon size={18} strokeWidth={1.75} aria-hidden="true" />Bước {i + 1}</span><b>{title}</b></div>
        <p>{detail}</p>
        {i === 2 && <div className="sci-branches"><span>TF-IDF</span><span>Sentence-BERT</span></div>}
      </li>)}</ol>
    </Panel>
    <Panel title="Công thức tính độ tương đồng" className="sci-formulas">
      {formulas.map(([title, purpose, formula, detail]) => <article key={title}>
        <header><h3>{title}</h3><small>{purpose}</small></header>
        <p className="sci-equation"><samp>{formula}</samp></p>
        <p>{detail}</p>
      </article>)}
    </Panel>
    <Panel title="Chỉ số đánh giá phân loại" className="sci-definitions">
      <p>Trong hai script đánh giá nội bộ, nhãn 1 là lớp dương. TP và TN là số dự đoán dương và âm đúng. FP là dương giả, FN là âm giả.</p>
      <dl>{[
        ['Accuracy', '(TP + TN) / (TP + TN + FP + FN)', 'Tỷ lệ dự đoán đúng trên tất cả các cặp.'],
        ['Precision', 'TP / (TP + FP)', 'Tỷ lệ đúng trong các cặp được dự đoán dương.'],
        ['Recall', 'TP / (TP + FN)', 'Tỷ lệ cặp dương thực sự được tìm thấy.'],
        ['F1-score', '2TP / (2TP + FP + FN)', 'Trung bình điều hòa của Precision và Recall.'],
      ].map(([name, equation, meaning]) => <div key={name}>
        <dt>{name}</dt><dd className="sci-equation"><span className="sr-only">{equation}</span>
            <span className="sci-fraction" aria-hidden="true">{equation.split(' / ').map(part => <span key={part}>{part}</span>)}</span>
          </dd><dd>{meaning}</dd>
      </div>)}</dl>
      <p>Chỉ số thuộc [0, 1] và được hiển thị theo %. Precision, Recall và F1 nội bộ dùng chế độ nhị phân và nhận 0 nếu mẫu số bằng 0. Ô thiếu trong kết quả được giữ riêng.</p>
    </Panel>
  </>;
}
