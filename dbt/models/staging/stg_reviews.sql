-- comment null = khách không để lại bình luận (không fill).
select
    cast(review_id as string)        as review_id,
    cast(order_id as string)         as order_id,
    cast(reviewed_at as datetime)    as reviewed_at,
    cast(rating as int64)            as rating,
    comment                          as review_comment
from {{ source('raw', 'reviews') }}
