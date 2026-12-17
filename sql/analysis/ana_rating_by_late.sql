-- H5 / câu 6: rating theo giao trễ × category × carrier. Mẫu số = đơn CÓ review (thiếu review ≠ 0 điểm).
-- Liên hệ quan sát, không phải nhân quả.
select
  main_category,
  carrier,
  is_late,
  count(*)                                                   as n_delivered,
  countif(has_review)                                        as n_reviews,
  safe_divide(countif(has_review), count(*))                 as response_rate,
  avg(rating)                                                as avg_rating,
  safe_divide(countif(rating <= 2), countif(has_review))      as low_rating_share,
  safe_divide(countif(rating = 5), countif(has_review))      as five_star_share
from `jda-k1.Dan_Shopee_mart.fct_orders`
where is_delivered
group by 1, 2, 3
