#include "AnmLoadedStartScript.hpp"
#include "EnemyLaserType1.hpp"
#include "ItemManager.hpp"
#include <math.h>

// Target41F400, slot14h / RET4 / integer EAX count. Count every segment;
// only the outer16-unit rectangle permits animation or nested item creation.
int EnemyLaserType1View::Clear(int spawnItems)
{
    float distance;
    int count = 0;
    distance = 6.0f;
    EnemyLaserVectorView step;
    step.FromAngleMagnitude(angle, 6.0f);
    AnmFloat3View point;
    point = AnmFloat3View(step.x + position.x, step.y + position.y, position.z);
    step.z = 0.0f;
    step.x += step.x;
    step.y += step.y;
    if (12.0f < length)
    {
        do
        {
            ++count;
            if (!(point.x + 16.0f <= -192.0f) &&
                !(point.x - 16.0f >= 192.0f))
            {
                float animationY = point.y + 16.0f;
                if (!(animationY <= 0.0f) &&
                    !(point.y - 16.0f >= 448.0f))
                {
                    int scriptIndex = request.color * 2 + 0x11;
                    AnmLoadedView *resource =
                        reinterpret_cast<EnemyLaserManagerStorageView *>(
                            g_EnemyLaserManager)->effectResource;
                    AnmVmView *vm = g_AnmRenderManagerView->AllocateVm();
                    unsigned int flags = vm->flags35C;
                    vm->flags35C = flags | 0x40000000u;
                    vm->renderLayer = 0;
                    AnmFloat3View *effectPosition = &vm->positionOffset;
                    effectPosition->x = point.x + 224.0f;
                    effectPosition->y = animationY;
                    effectPosition->z = point.z;
                    StartAnmLoadedScript(resource, vm, scriptIndex);
                    g_AnmRenderManagerView->AddVmVariant0(vm);
                    if (spawnItems != 0 &&
                        !(point.x + 32.0f <= -192.0f) &&
                        !(point.x - 32.0f >= 192.0f) &&
                        !(point.y + 32.0f <= 0.0f) &&
                        !(point.y - 32.0f >= 448.0f))
                        g_ItemManager->Spawn(
                            &point, 8, 0xffffffffu, -1.5707964f, 0.6f);
                }
            }
            point.x += step.x;
            point.y += step.y;
            point.z += step.z;
            distance += 12.0f;
        } while (distance + 6.0f < length);
    }
    state = 1;
    return count;
}

// Rotate X/Y into laser-local space; the caller keeps the relative copy.
static void RotateType1Point(AnmFloat3View *result,
    const AnmFloat3View *position, float angle)
{
    const double inverseAngle = -static_cast<double>(angle);
    float sine = static_cast<float>(sin(inverseAngle));
    float cosine = static_cast<float>(cos(inverseAngle));
    result->x = static_cast<float>(position->x * cosine - sine * position->y);
    result->y = static_cast<float>(sine * position->x + cosine * position->y);
}

// Target41F670, slot20h / RET8: does a circle of the given radius overlap the
// laser rectangle? In laser-local space the beam spans [0, length] along X and
// [-width/2, width/2] along Y. Returns 2 on overlap, matching the Type0 point
// check. Unordered compares do not reject.
int EnemyLaserType1View::CheckPoint(EnemyLaserVectorView *point, float radius)
{
    AnmFloat3View rotated(point->x - position.x, point->y - position.y,
        point->z - position.z);
    AnmFloat3View lower = rotated;
    RotateType1Point(&rotated, &lower, angle);
    lower.x = rotated.x - radius;
    lower.y = rotated.y - radius;
    AnmFloat3View upper;
    upper.x = rotated.x + radius;
    upper.y = rotated.y + radius;
    if (!(lower.x > length) && !(width * 0.5f < lower.y) &&
        !(upper.x < 0.0f) && !(width * -0.5f > upper.y))
        return 2;
    return 0;
}
